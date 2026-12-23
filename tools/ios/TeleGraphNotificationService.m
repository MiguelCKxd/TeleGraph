#import <UserNotifications/UserNotifications.h>
#import <Intents/Intents.h>
#import "TGNotificationPresentation.m"

#import <CommonCrypto/CommonHMAC.h>
#import <fcntl.h>
#import <sys/file.h>
#import <sys/mman.h>
#import <sys/stat.h>
#import <unistd.h>

#define TG_GROUP_NOTICES 1

typedef NS_ENUM(unsigned, TGStage) { TGAbsent, TGPreparing, TGHanded, TGContended };
typedef NS_ENUM(unsigned, TGMemoryOp) { TGRead, TGReserve, TGComplete };
static const uint64_t TGWindow = 2 * NSEC_PER_SEC;
enum { TGCapacity = 64 };

// The shared token only suggests another OS lookup. A token match alone can
// never silence an alert or remove a card. It cannot be decrypted to recover
// Telegram IDs; the group receives no title, body, request ID or photo.
typedef struct {
    unsigned char identity[32];
    uint64_t time;
} TGEntry;
typedef struct {
    uint32_t version;
    unsigned char key[16];
    TGEntry entries[TGCapacity];
} TGNoticeMemory;

static TGStage sharedNotice(NSString *group, NSURL *root, NSArray *identity, uint64_t now) {
    if (!group || !root || identity.count != 3) return TGAbsent;
    NSString *name = [group stringByAppendingString:@"/nd1"];
    const char *path = name.UTF8String;
    if (!path || strlen(path) > 31) return TGAbsent; // Darwin PSHMNAMLEN.
    int guard = open(root.fileSystemRepresentation, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (guard < 0) return TGAbsent;
    if (flock(guard, LOCK_EX | LOCK_NB) < 0) {
        TGStage result = errno == EWOULDBLOCK ? TGContended : TGAbsent;
        close(guard);
        return result;
    }
    // Darwin shared-memory FDs cannot be flocked. The existing App Group
    // directory supplies a crash-released advisory lock; no file is created.
    TGStage result = TGAbsent;
    int fd = shm_open(path, O_RDWR | O_CREAT, 0600);
    TGNoticeMemory *mem = MAP_FAILED;
    if (fd >= 0) {
        struct stat st;
        // Darwin fstat reports the allocation rounded to the VM page size.
        if (fstat(fd, &st) == 0 &&
            (st.st_size >= (off_t)sizeof(*mem) || (!st.st_size && !ftruncate(fd, sizeof(*mem)))))
            mem = mmap(NULL, sizeof(*mem), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        close(fd);
    }
    if (mem != MAP_FAILED) {
        BOOL live = NO;
        NSUInteger slot = 0;
        for (NSUInteger i = 0; i < TGCapacity; ++i) {
            TGEntry *e = &mem->entries[i];
            if (e->time && now >= e->time && now - e->time >= TGWindow) memset(e, 0, sizeof(*e));
            live |= e->time != 0;
            if (e->time < mem->entries[slot].time) slot = i;
        }
        // An older schema has a different object name. A partially initialized
        // new object or an expired window can safely start with a fresh key.
        if (!live || mem->version != 1) {
            memset(mem, 0, sizeof(*mem));
            arc4random_buf(mem->key, sizeof(mem->key));
            mem->version = 1;
        }
        uint64_t coordinates[3] = {[identity[0] unsignedLongLongValue], [identity[1] unsignedLongLongValue],
                                   [identity[2] unsignedLongLongValue]};
        unsigned char token[32];
        CCHmac(kCCHmacAlgSHA256, mem->key, sizeof(mem->key), coordinates, sizeof(coordinates), token);
        for (NSUInteger i = 0; i < TGCapacity; ++i) {
            if (mem->entries[i].time && !memcmp(mem->entries[i].identity, token, sizeof(token))) {
                slot = i; result = TGPreparing; break;
            }
        }
        if (result == TGAbsent) {
            TGEntry *e = &mem->entries[slot];
            __atomic_store_n(&e->time, 0, __ATOMIC_SEQ_CST); // owner may be killed here
            memcpy(e->identity, token, sizeof(token));
            __atomic_store_n(&e->time, now, __ATOMIC_RELEASE);
        }
        munmap(mem, sizeof(*mem));
    }
    close(guard);
    return result;
}

static TGStage localNotice(UNUserNotificationCenter *center, NSArray *identity, TGMemoryOp op, uint64_t now) {
    if (!center || !identity) return TGAbsent;
    static char recentKey;
    @synchronized (center) {
        NSMutableArray *recent = objc_getAssociatedObject(center, &recentKey);
        if (!recent) {
            recent = [NSMutableArray array];
            objc_setAssociatedObject(center, &recentKey, recent, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
        }
        TGStage state = TGAbsent;
        for (NSInteger i = recent.count - 1; i >= 0; --i) {
            NSArray *entry = recent[i];
            uint64_t then = [entry[1] unsignedLongLongValue];
            // Concurrent readers can obtain their monotonic timestamps in the
            // opposite order from the center lock. A newer entry is still live.
            if (now >= then && now - then >= TGWindow) [recent removeObjectAtIndex:i];
            else if ([entry[0] isEqual:identity]) {
                state = [entry[2] unsignedIntValue];
                if (op == TGComplete && state != TGHanded) recent[i] = @[identity, @(now), @(TGHanded)];
                return state;
            }
        }
        if (op != TGRead) {
            if (recent.count == TGCapacity) [recent removeObjectAtIndex:0];
            [recent addObject:@[identity, @(now), @(op == TGComplete ? TGHanded : TGPreparing)]];
        }
        return state;
    }
}

// Each asynchronous donation, timeout and expiration belongs to its own request.
@interface TGNoticeDelivery : NSObject
@property(copy) void (^handler)(UNNotificationContent *);
@property(strong) UNNotificationContent *generic;
@property(copy) UNNotificationContent *(^permittedFallback)(void);
@property(copy) BOOL (^policyAllowsPreview)(void);
@property BOOL providerAgainstLocal;
@property(copy) NSString *memoryGroup;
@property(strong) NSURL *memoryRoot;
- (BOOL)finish:(UNNotificationContent *)content;
- (void)checkIdentity:(NSArray *)identity requestID:(NSString *)incomingID inCenter:(UNUserNotificationCenter *)center;
- (void)expire;
@end

@implementation TGNoticeDelivery {
    BOOL _waiting, _quiet, _expiring, _priorHasPhoto, _reserved, _rechecked;
    NSUInteger _lookupGeneration;
    NSString *_requestID;
    NSArray *_previousIDs, *_identity;
    UNUserNotificationCenter *_center;
    UNNotificationContent *_prepared;
}

- (BOOL)finish:(UNNotificationContent *)content {
    void (^handler)(UNNotificationContent *);
    NSArray *remove = nil, *handed = nil;
    UNUserNotificationCenter *memoryCenter = nil;
    UNUserNotificationCenter *center = nil;
    @synchronized (self) {
        handler = self.handler;
        if (!handler) return NO;
        content = content ?: self.generic;
        if (_waiting) { _prepared = content; return NO; }
        if ((self.providerAgainstLocal && providerIdentityForContent(content)) ||
            [content.userInfo[@"TeleGraphIndividualMessage"] isEqual:@YES]) {
            BOOL permitted = !self.policyAllowsPreview || self.policyAllowsPreview();
            TGStage local = TGAbsent, shared = TGAbsent;
            if (permitted && _identity && _center) {
                if (!self.providerAgainstLocal) {
                    uint64_t now = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
                    TGMemoryOp operation = _reserved ? TGRead : TGReserve;
                    local = localNotice(_center, _identity, operation, now);
                    if (!_reserved) shared = sharedNotice(self.memoryGroup, self.memoryRoot, _identity, now);
                    _reserved = YES;
                    handed = _identity; memoryCenter = _center;
                }
                BOOL verifyVisible = _quiet && _previousIDs.count;
                if (!_expiring && !_rechecked && (verifyVisible || (!_quiet && (local != TGAbsent || shared != TGAbsent)))) {
                    // During photo preparation a request identifier can come to name a
                    // different card. Re-read before removing any earlier identifier.
                    // A concurrent handoff which was not yet visible gets its brief grace period.
                    _rechecked = YES;
                    _waiting = YES;
                    _prepared = content;
                    NSUInteger generation = ++_lookupGeneration;
                    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, verifyVisible ? 0 : 8 * NSEC_PER_MSEC),
                                   dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
                        [self queryCenter:generation deadline:32];
                    });
                    return NO;
                }
            }
            // A completed local handoff used exact numeric IDs. Between
            // processes only an exact card from Apple can justify attenuation.
            BOOL remembered = local == TGHanded;
            if (!permitted) content = self.generic;
            else if (_quiet || remembered) {
                UNMutableNotificationContent *passive = [content mutableCopy];
                passive.sound = nil;
                NSMutableDictionary *info = [passive.userInfo mutableCopy];
                if (!_expiring && _previousIDs.count && (!_priorHasPhoto || [content.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES])) {
                    remove = _previousIDs;
                    center = _center;
                    info[@"TeleGraphReplacedDelivered"] = @YES;
                } else info[@"TeleGraphQuietRepeat"] = @YES;
                passive.userInfo = info;
                if (@available(iOS 15, *)) passive.interruptionLevel = UNNotificationInterruptionLevelPassive;
                content = passive;
            }
        }
        self.handler = nil;
        self.generic = nil;
        self.permittedFallback = nil;
        self.policyAllowsPreview = nil;
        _prepared = nil;
        _previousIDs = nil;
        _identity = nil;
        _center = nil;
    }
    // Both calls occur before control returns to the system. The replacement is
    // already prepared; foreground delivery of this exact passive card is list-only.
    if (remove.count) [center removeDeliveredNotificationsWithIdentifiers:remove];
    handler(content);
    // If iOS ends the process inside the handler, other instances see at most
    // a pending claim. That alone must never suppress the next active alert.
    if (handed) {
        uint64_t now = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
        localNotice(memoryCenter, handed, TGComplete, now);
    }
    return YES;
}

- (void)resolveLookup:(BOOL)matched previousIDs:(NSArray *)previousIDs priorHasPhoto:(BOOL)priorHasPhoto generation:(NSUInteger)generation {
    UNNotificationContent *ready;
    @synchronized (self) {
        if (!_waiting || generation != _lookupGeneration) return;
        _waiting = NO;
        _quiet = matched;
        _previousIDs = [previousIDs copy];
        _priorHasPhoto = priorHasPhoto;
        ready = _prepared;
        _prepared = nil;
    }
    if (ready) [self finish:ready];
}

- (void)checkIdentity:(NSArray *)identity requestID:(NSString *)incomingID inCenter:(UNUserNotificationCenter *)center {
    if (!center || !incomingID.length) return;
    NSUInteger generation;
    @synchronized (self) {
        if (!self.handler) return;
        _waiting = YES; _center = center; _identity = [identity copy]; _requestID = [incomingID copy];
        generation = ++_lookupGeneration;
    }
    [self queryCenter:generation deadline:50];
}

- (void)queryCenter:(NSUInteger)generation deadline:(int64_t)milliseconds {
    UNUserNotificationCenter *center;
    NSArray *identity;
    NSString *incomingID;
    @synchronized (self) {
        if (!_waiting || generation != _lookupGeneration || !self.handler) return;
        center = _center; identity = _identity; incomingID = _requestID;
    }
    [center getDeliveredNotificationsWithCompletionHandler:^(NSArray *items) {
        NSMutableArray *earlier = [NSMutableArray array];
        BOOL matched = NO, priorHasPhoto = NO;
        for (UNNotification *item in items) {
            UNNotificationRequest *old = item.request;
            if (self.providerAgainstLocal && !actionableLocal(old)) continue;
            NSArray *previousIdentity = verifiedComparisonIdentity(old);
            if (!self.providerAgainstLocal && !previousIdentity) previousIdentity = originalSystemIdentity(old);
            if (![identity isEqual:previousIdentity]) continue;
            matched = YES;
            priorHasPhoto |= [old.content.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES];
            if (old.identifier.length && ![old.identifier isEqual:incomingID]) [earlier addObject:old.identifier];
        }
        [self resolveLookup:matched previousIDs:earlier priorHasPhoto:priorHasPhoto generation:generation];
    }];
    // The center and Siri run independently. The deadline bounds any additional
    // presentation delay without blocking the calling queue or its callbacks.
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, milliseconds * NSEC_PER_MSEC), dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
        [self resolveLookup:NO previousIDs:nil priorHasPhoto:NO generation:generation];
    });
}

- (void)expire {
    UNNotificationContent *fallback;
    @synchronized (self) {
        if (!self.handler) return;
        _waiting = NO;
        _expiring = YES;
        fallback = _prepared ?: (self.permittedFallback ? self.permittedFallback() : nil);
    }
    [self finish:fallback];
}
@end

@interface TeleGraphNotificationService : UNNotificationServiceExtension
@property(strong) NSMutableSet<TGNoticeDelivery *> *pending;
@end

@implementation TeleGraphNotificationService

static BOOL accountAllowed(NSDictionary *policy, NSNumber *account) {
    return account && [policy[@"accounts"] isKindOfClass:NSArray.class] && [policy[@"accounts"] containsObject:account];
}

- (UNUserNotificationCenter *)noticeCenter {
    return UNUserNotificationCenter.currentNotificationCenter;
}

- (void)didReceiveNotificationRequest:(UNNotificationRequest *)request
                  withContentHandler:(void (^)(UNNotificationContent *))handler {
    UNMutableNotificationContent *content = [request.content mutableCopy];
    if (content.userInfo[@"TeleGraphMessageRoute"] || content.userInfo[@"TeleGraphQuietRepeat"] || content.userInfo[@"TeleGraphIndividualMessage"] || content.userInfo[@"TeleGraphReplacedDelivered"] || content.userInfo[@"TeleGraphHasSenderPhoto"]) {
        NSMutableDictionary *clean = [content.userInfo mutableCopy];
        [clean removeObjectsForKeys:@[@"TeleGraphMessageRoute", @"TeleGraphQuietRepeat", @"TeleGraphIndividualMessage", @"TeleGraphReplacedDelivered", @"TeleGraphHasSenderPhoto"]];
        content.userInfo = clean;
    }
    UNMutableNotificationContent *generic = [content mutableCopy];
    generic.title = @"TeleGraph"; generic.subtitle = @"";
    generic.body = NSLocalizedString(@"New message", nil);
    generic.categoryIdentifier = @""; generic.threadIdentifier = @"";
    generic.attachments = @[];
    TGNoticeDelivery *delivery = [TGNoticeDelivery new];
    delivery.generic = generic;
    __weak TGNoticeDelivery *weakDelivery = delivery;
    __weak TeleGraphNotificationService *weakService = self;
    delivery.handler = ^(UNNotificationContent *presented) {
        TeleGraphNotificationService *service = weakService;
        TGNoticeDelivery *finished = weakDelivery;
        @synchronized (service) { if (finished) [service.pending removeObject:finished]; }
        handler(presented);
    };
    @synchronized (self) {
        if (!self.pending) self.pending = [NSMutableSet set];
        [self.pending addObject:delivery];
    }
    os_log_info(TGNoticeLog(), "extension: received");
    // Only this extension may designate a preview as a CarPlay message.
    if ([@[@"TeleGraphReply", @"TeleGraphMessage", @"TeleGraphReadOnly", @"r", @"m", @"gr", @"gm"] containsObject:content.categoryIdentifier])
        content.categoryIdentifier = @"";
    NSDictionary *envelope = content.userInfo;
    NSDictionary *wrapped = [envelope[@"data"] isKindOfClass:NSDictionary.class] ? envelope[@"data"] : nil;
    NSDictionary *outerIDs = messageIDs(envelope);
    NSDictionary *innerIDs = wrapped ? messageIDs(wrapped) : nil;
    BOOL nested = wrapped && (wrapped[@"custom"] || wrapped[@"user_id"] || wrapped[@"userId"] || innerIDs.count || !innerIDs);
    NSDictionary *payload = nested ? wrapped : envelope;
    NSDictionary *custom = nested ? innerIDs : outerIDs;
    NSDictionary *aps = [envelope[@"aps"] isKindOfClass:NSDictionary.class] ? envelope[@"aps"] : nil;
    NSDictionary *alert = [aps[@"alert"] isKindOfClass:NSDictionary.class] ? aps[@"alert"] : nil;
    NSNumber *account = recipient(payload);
    if (!custom || !outerIDs || (nested &&
        ((outerIDs.count && ![outerIDs isEqual:custom]) ||
         ((envelope[@"user_id"] || envelope[@"userId"]) && ![recipient(envelope) isEqual:account])))) {
        os_log_info(TGNoticeLog(), "preview: conflicting envelope");
        [delivery finish:nil];
        return;
    }
    NSString *key = alert[@"loc-key"] ?: payload[@"loc_key"] ?: payload[@"loc-key"];
    if (![key isKindOfClass:NSString.class]) key = @"";
    BOOL groupKey = [key hasPrefix:@"CHAT_MESSAGE_"];
    BOOL channelKey = [key hasPrefix:@"CHANNEL_MESSAGE_"];
    BOOL messageKey = [key hasPrefix:@"MESSAGE_"] || groupKey || channelKey;
    BOOL hidden = privateScope(envelope) || privateScope(wrapped) || privateKey(alert[@"loc-key"]) || privateKey(alert[@"title-loc-key"]);
    if ([key isEqual:@"MESSAGE_DELETED"]) {
        NSArray *route = deletedPushRoute(envelope);
        if (route) {
            // Complete after requesting removal; doing it after the content handler
            // can lose the work when iOS terminates the extension immediately.
            removeDeleted(route[0], route[1], route[2], [self noticeCenter], ^(NSUInteger result) {
                [delivery finish:content];
            });
            return;
        }
    }
    if (!custom[@"msg_id"]) {
        os_log_info(TGNoticeLog(), "preview: no message identity");
        [delivery finish:(messageKey || hidden) ? nil : content];
        return;
    }
    NSURL *root = [self previewRoot];
    if (!delivery.handler) return;
    NSURL *policyURL = [root URLByAppendingPathComponent:@"policy.plist"];
    NSDictionary *policy = policyURL ? [NSDictionary dictionaryWithContentsOfURL:policyURL] : nil;
    if (!accountAllowed(policy, account)) {
        os_log_info(TGNoticeLog(), "preview: account unavailable or restricted");
        UNMutableNotificationContent *redacted = [generic mutableCopy];
        if ([policy[@"generic"] isKindOfClass:NSString.class]) redacted.body = policy[@"generic"];
        [delivery finish:redacted];
        return;
    }
    if (hidden) {
        os_log_info(TGNoticeLog(), "preview: hidden by message");
        // Preserve the system's already-rendered private alert when its own
        // localization key requests it. A private inner key cannot upgrade it.
        [delivery finish:privateKey(alert[@"loc-key"]) ? content : nil];
        return;
    }
    for (NSDictionary *scope in @[envelope, wrapped ?: @{}]) {
        for (NSString *field in @[@"loc_key", @"loc-key"]) {
            if (scope[field] && ![scope[field] isEqual:key]) { [delivery finish:nil]; return; }
        }
    }
    NSArray *identity = remoteMessageIdentity(envelope);
    NSString *sourceCategory = request.content.categoryIdentifier;
    BOOL renderedCategory = !aps[@"category"] && [@[@"r",@"m",@"gr",@"gm"] containsObject:sourceCategory];
    NSArray *providerIdentity = aps[@"category"] ? providerReplyIdentity(envelope)
        : renderedCategory ? providerIdentityForContent(request.content) : nil;
    BOOL canReply = aps[@"category"] || renderedCategory ? providerIdentity != nil
        : identity && !channelKey && !separateEvent(envelope);
    if (canReply) content.categoryIdentifier = renderedCategory ? sourceCategory : @"TeleGraphReply";
    UNNotificationContent *(^permittedFallback)(void) = ^UNNotificationContent *{
        return accountAllowed([NSDictionary dictionaryWithContentsOfURL:policyURL], account) ? content : nil;
    };
    if (identity || providerIdentity) {
        @synchronized (delivery) {
            if (!delivery.handler) return;
            NSString *bundle = NSBundle.mainBundle.bundleIdentifier;
            if (identity && [bundle hasSuffix:@".notificationservice"]) {
                delivery.memoryGroup = [@"group." stringByAppendingString:bundle.stringByDeletingPathExtension];
                delivery.memoryRoot = root.URLByDeletingLastPathComponent;
            }
            delivery.providerAgainstLocal = !identity;
            delivery.policyAllowsPreview = ^BOOL{ return permittedFallback() != nil; };
        }
        if (identity) {
            NSMutableDictionary *info = [content.userInfo mutableCopy];
            info[@"TeleGraphIndividualMessage"] = @YES;
            content.userInfo = info;
        }
        if (!separateEvent(envelope))
            [delivery checkIdentity:identity ?: providerIdentity requestID:request.identifier inCenter:[self noticeCenter]];
    }
    os_log_info(TGNoticeLog(), "preview: permitted");
    // A group/chat identifier is distinct from the sender of a group message.
    NSNumber *channel = custom[@"channel_id"];
    NSNumber *chat = custom[@"chat_id"];
    NSNumber *senderChannel = custom[@"chat_from_broadcast_id"] ?: custom[@"chat_from_group_id"];
    NSNumber *sender = nil;
    NSString *conversation = nil;
    NSString *name = content.title;
    NSArray *arguments = alert[@"loc-args"] ?: payload[@"loc_args"] ?: payload[@"loc-args"];
    if (![arguments isKindOfClass:NSArray.class]) arguments = nil;
    NSString *first = [arguments.firstObject isKindOfClass:NSString.class] ? arguments.firstObject : nil;
    if (channelKey && channel && !senderChannel && !custom[@"chat_from_id"]) {
        sender = @(-1000000000000LL - channel.longLongValue);
    } else if (chat || channel) {
        // A group dialog's own image and title must not stand in for its author.
        // CHAT_MESSAGE_STORY has only the group's name, even when an ID is known.
        if (!groupKey || [key isEqual:@"CHAT_MESSAGE_STORY"] || !first.length || arguments.count < 2 ||
            ![arguments[1] isKindOfClass:NSString.class]) { [delivery finish:content]; return; }
        sender = senderChannel ? @(-1000000000000LL - senderChannel.longLongValue) : custom[@"chat_from_id"];
        conversation = arguments[1];
    } else if (!groupKey && !channelKey && (!key.length || messageKey) && !senderChannel && !custom[@"chat_from_id"] &&
               ![key isEqual:@"MESSAGE_RECURRING_PAY"]) {
        sender = custom[@"from_id"];
    }
    if (!sender) { [delivery finish:content]; return; }
    NSNumber *peer = channel ? @(-1000000000000LL - channel.longLongValue) : chat ? @(-chat.longLongValue) : sender;
    if (messageKey && first.length) name = first;
    if (!name.length) { [delivery finish:content]; return; }
    NSURL *folder = [root URLByAppendingPathComponent:account.stringValue isDirectory:YES];
    NSURL *photo = [folder URLByAppendingPathComponent:[sender.stringValue stringByAppendingPathExtension:@"jpg"]];
    NSDate *modified = nil;
    NSNumber *size = nil;
    [photo getResourceValue:&modified forKey:NSURLContentModificationDateKey error:nil];
    [photo getResourceValue:&size forKey:NSURLFileSizeKey error:nil];
    NSTimeInterval age = modified ? -modified.timeIntervalSinceNow : -1;
    NSData *bytes = age >= 0 && age < 3 * 86400 && size.unsignedLongLongValue <= 512 * 1024
        ? [NSData dataWithContentsOfURL:photo] : nil;
    os_log_info(TGNoticeLog(), "avatar: eligible file read=%{public}d", bytes.length > 0);
    NSString *thread = [NSString stringWithFormat:@"%@:%@", account, peer];
    if (identity && !separateEvent(envelope) && first.length &&
        [NSBundle.mainBundle.infoDictionary[@"TeleGraphCarPlayEnabled"] boolValue]) {
        NSMutableDictionary *info = [content.userInfo mutableCopy];
        info[@"TeleGraphMessageRoute"] = identity;
        content.userInfo = info;
        content.categoryIdentifier = canReply ? @"TeleGraphMessage" : @"TeleGraphReadOnly";
    }
    content.title = name;
    content.threadIdentifier = thread;
    // Give Siri the first opportunity to complete before asking the provider.
    if (!delivery.handler) return;
    INSendMessageIntent *intent = [TGNotificationPresentation intentForContent:content account:account.stringValue
        peer:peer.stringValue sender:sender.stringValue photo:bytes conversation:conversation];
    if (!intent) { [delivery finish:content]; return; }
    @synchronized (delivery) {
        if (!delivery.handler) return;
        delivery.permittedFallback = permittedFallback;
    }
    void (^updatePreview)(BOOL) = ^(BOOL donationCompleted) {
        @synchronized (intent) {
            if (!delivery.handler) return;
            if (!permittedFallback()) { [delivery finish:nil]; return; }
            NSError *updateError = nil;
            UNNotificationContent *updated = markSenderPhoto([content contentByUpdatingWithProvider:intent error:&updateError], intent);
            os_log_info(TGNoticeLog(), "communication: provider returned content=%{public}d error=%{public}d",
                        updated != nil, updateError != nil);
            // Siri donation and notification presentation can fail independently. If
            // the early attempt fails, keep the request for the donation callback.
            if (updated || donationCompleted) [delivery finish:permittedFallback() ? (updated ?: content) : nil];
        }
    };
    INInteraction *interaction = [[INInteraction alloc] initWithIntent:intent response:nil];
    interaction.direction = INInteractionDirectionIncoming;
    // If the early provider attempt fails and Siri never calls back, use
    // the same policy-checked fallback as system expiration. Leave a second
    // chance for a donation that completes just after the first attempt.
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 2 * NSEC_PER_SEC), dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
        [weakDelivery expire];
    });
    [interaction donateInteractionWithCompletion:^(NSError *donationError) {
        if (donationError) os_log_info(TGNoticeLog(), "communication: donation failed");
        updatePreview(YES);
    }];
    if (delivery.handler) {
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC), dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
            updatePreview(NO);
        });
    }
}

- (NSURL *)previewRoot {
    NSString *bundle = NSBundle.mainBundle.bundleIdentifier.stringByDeletingPathExtension;
    NSString *group = [NSString stringWithFormat:@"group.%@", bundle];
    return [[NSFileManager.defaultManager containerURLForSecurityApplicationGroupIdentifier:group]
        URLByAppendingPathComponent:@"NoticePreviews" isDirectory:YES];
}

- (void)serviceExtensionTimeWillExpire {
    os_log_info(TGNoticeLog(), "extension: system expiration");
    NSArray *pending;
    @synchronized (self) { pending = self.pending.allObjects; }
    for (TGNoticeDelivery *delivery in pending) [delivery expire];
}
@end
