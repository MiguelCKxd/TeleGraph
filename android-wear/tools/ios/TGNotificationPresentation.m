// Shared by the phone and its Notification Service Extension. No network or credentials.
#import <UserNotifications/UserNotifications.h>
#import <Intents/Intents.h>
#import <UIKit/UIKit.h>
#import <ImageIO/ImageIO.h>
#import <os/log.h>
#import <objc/runtime.h>

static os_log_t TGNoticeLog(void) {
    static os_log_t log;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ log = os_log_create("TeleGraph", "NotificationPresentation"); });
    return log;
}

// Accept only integral Telegram IDs. They are also used as local filenames.
static NSNumber *positiveID(id value) {
    if (![value isKindOfClass:NSNumber.class] && ![value isKindOfClass:NSString.class]) return nil;
    if ([value isKindOfClass:NSNumber.class] && CFGetTypeID((__bridge CFTypeRef)value) == CFBooleanGetTypeID()) return nil;
    NSString *text = [value description];
    long long number = text.longLongValue;
    return number > 0 && number < (1LL << 53) && [text isEqualToString:[@(number) stringValue]] ? @(number) : nil;
}

static BOOL privateKey(id key) {
    return [key isKindOfClass:NSString.class] &&
        ([key containsString:@"NOTEXT"] || [key containsString:@"NO_TEXT"] ||
         [key hasPrefix:@"ENCRYPTED"] || [key containsString:@"HIDDEN"]);
}

// Compare complete identity sets across representations. Do not combine a sender
// from one scope with a recipient or message from another.
static NSDictionary *routingIDs(NSDictionary *part) {
    NSMutableDictionary *ids = [NSMutableDictionary dictionary];
    for (NSString *field in @[@"msg_id", @"from_id", @"chat_id", @"channel_id", @"chat_from_id",
                               @"chat_from_broadcast_id", @"chat_from_group_id"]) {
        if (!part[field]) continue;
        NSNumber *value = positiveID(part[field]);
        if (!value) return nil;
        ids[field] = value;
    }
    if ((ids[@"chat_id"] && ids[@"channel_id"]) ||
        (ids[@"chat_from_group_id"] && ids[@"chat_from_broadcast_id"])) return nil;
    return ids;
}

static NSDictionary *messageIDs(NSDictionary *scope) {
    NSDictionary *flat = routingIDs(scope);
    if (!scope[@"custom"] || !flat) return flat;
    if (![scope[@"custom"] isKindOfClass:NSDictionary.class]) return nil;
    NSDictionary *custom = routingIDs(scope[@"custom"]);
    return flat.count && ![flat isEqual:custom] ? nil : custom;
}

static NSNumber *recipient(NSDictionary *scope) {
    NSNumber *account = positiveID(scope[@"user_id"] ?: scope[@"userId"]);
    if (scope[@"userId"] && ![account isEqual:positiveID(scope[@"userId"])]) return nil;
    return account;
}

static BOOL privateScope(NSDictionary *scope) {
    NSDictionary *custom = [scope[@"custom"] isKindOfClass:NSDictionary.class] ? scope[@"custom"] : nil;
    return scope[@"p"] || scope[@"encryption_id"] || custom[@"encryption_id"] || custom[@"p"] ||
        privateKey(custom[@"loc_key"]) || privateKey(custom[@"loc-key"]) || privateKey(custom[@"title-loc-key"]) ||
        privateKey(scope[@"loc_key"]) || privateKey(scope[@"loc-key"]) || privateKey(scope[@"title-loc-key"]);
}

// Keep the identity used to compare messages independent from action eligibility.
static NSArray *telegramMessageIdentity(NSDictionary *info, BOOL providerReply) {
    if (![info isKindOfClass:NSDictionary.class]) return nil;
    NSDictionary *aps = [info[@"aps"] isKindOfClass:NSDictionary.class] ? info[@"aps"] : nil;
    NSDictionary *alert = [aps[@"alert"] isKindOfClass:NSDictionary.class] ? aps[@"alert"] : nil;
    NSDictionary *data = [info[@"data"] isKindOfClass:NSDictionary.class] ? info[@"data"] : nil;
    NSDictionary *outer = messageIDs(info), *inner = data ? messageIDs(data) : nil;
    if (!outer || (info[@"data"] && (!data || !inner))) return nil;
    BOOL nested = data && (data[@"custom"] || data[@"user_id"] || data[@"userId"] || inner.count);
    NSDictionary *payload = nested ? data : info;
    NSDictionary *ids = nested ? inner : outer;
    NSNumber *account = recipient(payload), *message = ids[@"msg_id"];
    if (!account || !message || privateScope(info) || privateScope(data) || privateKey(alert[@"title-loc-key"]) ||
        (nested && ((outer.count && ![outer isEqual:inner]) ||
        ((info[@"user_id"] || info[@"userId"]) && ![recipient(info) isEqual:account])))) return nil;
    NSString *key = alert[@"loc-key"] ?: payload[@"loc_key"] ?: payload[@"loc-key"];
    if (key && ![key isKindOfClass:NSString.class]) return nil;
    for (NSDictionary *scope in @[info, data ?: @{}]) {
        for (NSString *field in @[@"loc_key", @"loc-key"]) if (scope[field] && ![scope[field] isEqual:key]) return nil;
    }
    NSNumber *chat = ids[@"chat_id"], *channel = ids[@"channel_id"];
    if (providerReply) {
        id category = aps[@"category"];
        BOOL group = [category isEqual:@"gr"] || [category isEqual:@"gm"];
        if ((!group && ![category isEqual:@"r"] && ![category isEqual:@"m"]) ||
            group != (chat != nil || channel != nil) || message.longLongValue > INT32_MAX ||
            [key hasPrefix:@"CHANNEL_"] || (ids[@"from_id"] && group)) return nil;
    }
    if (key) {
        NSString *prefix = (chat || channel) ? @"CHAT_MESSAGE_" : @"MESSAGE_";
        if (channel && [key hasPrefix:@"CHANNEL_MESSAGE_"]) prefix = @"CHANNEL_MESSAGE_";
        if (![key hasPrefix:prefix]) return nil;
        static NSSet *single;
        static dispatch_once_t once;
        dispatch_once(&once, ^{
            single = [NSSet setWithArray:@[@"TEXT", @"PHOTO", @"VIDEO", @"AUDIO", @"DOCUMENT", @"STICKER",
                @"GIF", @"ROUND", @"CONTACT", @"GEO", @"GEOLIVE", @"POLL", @"QUIZ", @"GAME"]];
        });
        if (![single containsObject:[key substringFromIndex:prefix.length]]) return nil;
    } else {
        id body = alert ? alert[@"body"] : aps[@"alert"];
        if (!providerReply || ![body isKindOfClass:NSString.class] || ![body length]) return nil;
    }
    if ((chat && chat.longLongValue >= 1000000000000LL) || channel.longLongValue >= 1000000000000LL) return nil;
    if (!chat && !channel && (ids[@"chat_from_id"] || ids[@"chat_from_group_id"] || ids[@"chat_from_broadcast_id"])) return nil;
    NSNumber *peer = channel ? @(-1000000000000LL - channel.longLongValue) : chat ? @(-chat.longLongValue) : ids[@"from_id"];
    return peer ? @[account, peer, message] : nil;
}

static NSArray *remoteMessageIdentity(NSDictionary *info) {
    return telegramMessageIdentity(info, NO);
}

static BOOL remoteRequest(UNNotificationRequest *request) {
    return [request.trigger isKindOfClass:UNPushNotificationTrigger.class];
}

static NSArray *deliveredIdentity(UNNotificationRequest *request) {
    if (remoteRequest(request)) {
        if (![request.content.userInfo[@"TeleGraphIndividualMessage"] isEqual:@YES]) return nil;
        return remoteMessageIdentity(request.content.userInfo);
    }
    if (![request.identifier hasPrefix:@"tgas-msg-"] || request.trigger) return nil;
    NSArray *ids = request.content.userInfo[@"TeleGraphLocalMessage"];
    if (![ids isKindOfClass:NSArray.class] || ids.count != 3 || !positiveID(ids[0]) || !positiveID(ids[2])) return nil;
    if (![ids[1] isKindOfClass:NSNumber.class] || ![ids[1] longLongValue] ||
        CFGetTypeID((__bridge CFTypeRef)ids[1]) == CFBooleanGetTypeID()) return nil;
    return ids;
}

// A list, read range, edit or album may refer to this ID without representing
// the same individual delivery. Comparison never grants a right to reply.
static BOOL separateEvent(NSDictionary *info) {
    if (![info isKindOfClass:NSDictionary.class]) return YES;
    NSDictionary *data = [info[@"data"] isKindOfClass:NSDictionary.class] ? info[@"data"] : nil;
    for (NSDictionary *scope in @[info, data ?: @{}]) {
        NSDictionary *custom = [scope[@"custom"] isKindOfClass:NSDictionary.class] ? scope[@"custom"] : nil;
        for (NSString *field in @[@"edit_date", @"schedule", @"messages", @"max_id", @"grouped_id"])
            if (scope[field] || custom[field]) return YES;
    }
    return NO;
}

// Telegram gives individual reply actions to r/m and gr/gm. A category may
// accompany an already localized alert, without a loc-key. Validate the same
// account, dialog and message as for a localized template before accepting it.
static NSArray *providerReplyIdentity(NSDictionary *info) {
    if (separateEvent(info)) return nil;
    for (NSDictionary *scope in @[info, [info[@"data"] isKindOfClass:NSDictionary.class] ? info[@"data"] : @{}]) {
        NSDictionary *custom = [scope[@"custom"] isKindOfClass:NSDictionary.class] ? scope[@"custom"] : nil;
        for (NSString *key in @[@"story_id", @"reaction", @"reaction_id", @"call_id", @"random_id"])
            if (scope[key] || custom[key]) return nil;
        if (privateScope(custom)) return nil;
    }
    return telegramMessageIdentity(info, YES);
}

// Some system-rendered cards keep the category on the content object. Keep
// all original alert flags and reject conflicting categories. A blank current
// category can be a privacy decision made by the extension.
static NSArray *providerIdentityForContent(UNNotificationContent *content) {
    NSString *category = content.categoryIdentifier;
    if (!category.length) return nil;
    NSDictionary *info = content.userInfo;
    NSDictionary *aps = [info[@"aps"] isKindOfClass:NSDictionary.class] ? info[@"aps"] : nil;
    BOOL own = [category isEqual:@"TeleGraphReply"] || [category isEqual:@"TeleGraphMessage"];
    if (aps[@"category"])
        return (own || [category isEqual:aps[@"category"]]) ? providerReplyIdentity(info) : nil;
    if (!aps || !([category isEqual:@"r"] || [category isEqual:@"m"] ||
                  [category isEqual:@"gr"] || [category isEqual:@"gm"])) return nil;
    NSMutableDictionary *payload = [info mutableCopy], *system = [aps mutableCopy];
    system[@"category"] = category;
    payload[@"aps"] = system;
    return providerReplyIdentity(payload);
}

static BOOL hasSenderPhoto(UNNotificationContent *content) {
    return [content.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES];
}

static BOOL preferProvider(UNNotificationContent *remote, UNNotificationContent *local) {
    // A provider's unprocessed APNs fields cannot attest to a prepared sender image.
    BOOL processed = [remote.categoryIdentifier isEqual:@"TeleGraphMessage"] || [remote.categoryIdentifier isEqual:@"TeleGraphReply"];
    return (processed && hasSenderPhoto(remote)) || !hasSenderPhoto(local);
}

static BOOL actionableLocal(UNNotificationRequest *request) {
    NSString *category = request.content.categoryIdentifier;
    return !remoteRequest(request) && ([category isEqual:@"TeleGraphReply"] || [category isEqual:@"TeleGraphMessage"]);
}

static NSArray *verifiedComparisonIdentity(UNNotificationRequest *request) {
    if (remoteRequest(request) && separateEvent(request.content.userInfo)) return nil;
    return deliveredIdentity(request);
}

// A non-mutable APNs alert goes straight to the system. Compare its complete
// individual identity only with a separately verified card; never grant it
// reply, avatar, or deletion privileges. Unmarked mutable alerts can be redactions.
static NSArray *originalSystemIdentity(UNNotificationRequest *request) {
    NSDictionary *info = request.content.userInfo;
    if (!remoteRequest(request) || info[@"TeleGraphIndividualMessage"] || info[@"TeleGraphHasSenderPhoto"] ||
        info[@"TeleGraphQuietRepeat"] || info[@"TeleGraphReplacedDelivered"]) return nil;
    NSDictionary *aps = [info[@"aps"] isKindOfClass:NSDictionary.class] ? info[@"aps"] : nil;
    if (aps[@"category"] || ![aps[@"alert"] isKindOfClass:NSDictionary.class] ||
        (aps[@"mutable-content"] && ![aps[@"mutable-content"] isEqual:@0]) || separateEvent(info)) return nil;
    return remoteMessageIdentity(info);
}

// A deletion push must explicitly name one account, one dialog and its server IDs.
// Multiple representations are accepted only when they describe the same event.
static NSArray *deletedPushRoute(NSDictionary *info) {
    if (![info isKindOfClass:NSDictionary.class] || privateScope(info)) return nil;
    NSDictionary *aps = [info[@"aps"] isKindOfClass:NSDictionary.class] ? info[@"aps"] : nil;
    NSDictionary *alert = [aps[@"alert"] isKindOfClass:NSDictionary.class] ? aps[@"alert"] : nil;
    NSDictionary *data = info[@"data"];
    if (data && (![data isKindOfClass:NSDictionary.class] || privateScope(data))) return nil;
    BOOL deleted = NO;
    NSNumber *account = nil, *peer = nil;
    NSString *messages = nil;
    for (NSDictionary *scope in @[info, data ?: @{}, alert ?: @{}]) {
        for (NSString *key in @[@"loc-key", @"loc_key"]) {
            if (!scope[key]) continue;
            if (![scope[key] isEqual:@"MESSAGE_DELETED"]) return nil;
            deleted = YES;
        }
    }
    if (!deleted) return nil;
    for (NSDictionary *scope in @[info, data ?: @{}]) {
        NSNumber *owner = recipient(scope);
        if ((scope[@"user_id"] || scope[@"userId"]) && (!owner || (account && ![owner isEqual:account]))) return nil;
        if (owner) account = owner;
        NSDictionary *custom = scope[@"custom"];
        if (custom && ![custom isKindOfClass:NSDictionary.class]) return nil;
        for (NSDictionary *part in @[scope, custom ?: @{}]) {
            if (!part[@"messages"] && !part[@"channel_id"] && !part[@"chat_id"] && !part[@"from_id"]) continue;
            NSDictionary *ids = routingIDs(part);
            NSNumber *channel = ids[@"channel_id"], *chat = ids[@"chat_id"], *user = ids[@"from_id"];
            if (!ids || ids.count != 1 || channel.longLongValue >= 1000000000000LL || chat.longLongValue >= 1000000000000LL)
                return nil;
            NSNumber *address = channel ? @(-1000000000000LL - channel.longLongValue) : chat ? @(-chat.longLongValue) : user;
            NSString *list = part[@"messages"];
            if (!address || ![list isKindOfClass:NSString.class] || !list.length || list.length > 4096 ||
                (peer && ![address isEqual:peer]) || (messages && ![list isEqual:messages])) return nil;
            messages = list;
            peer = address;
        }
    }
    if (!account || !peer || !messages) return nil;
    NSMutableSet *ids = [NSMutableSet set];
    for (NSString *token in [messages componentsSeparatedByString:@","]) {
        NSNumber *ident = positiveID(token);
        if (!ident || ident.longLongValue > INT32_MAX) return nil;
        [ids addObject:ident];
    }
    return @[account, peer, ids.allObjects];
}

static void removeDeleted(NSNumber *account, NSNumber *peer, NSArray *messages, UNUserNotificationCenter *center,
                          void (^completion)(NSUInteger)) {
    NSSet *deleted = [NSSet setWithArray:messages];
    [center getDeliveredNotificationsWithCompletionHandler:^(NSArray *items) {
        NSMutableArray *remove = [NSMutableArray array];
        for (UNNotification *entry in items) {
            UNNotificationRequest *request = entry.request;
            NSArray *route = deliveredIdentity(request);
            if (!route || ![route[0] isEqual:account] || ![deleted containsObject:route[2]] || !request.identifier.length) continue;
            // UpdateDeleteMessages without a peer uses the account-wide non-channel ID space.
            if (peer.longLongValue ? ![route[1] isEqual:peer] : [route[1] longLongValue] <= -1000000000000LL) continue;
            [remove addObject:request.identifier];
        }
        if (remove.count) [center removeDeliveredNotificationsWithIdentifiers:remove];
        if (completion) completion(remove.count ? UIBackgroundFetchResultNewData : UIBackgroundFetchResultNoData);
    }];
}

// Only discard a request ID after the system has returned both cards in the same
// delivered snapshot. Prefer the actual remote with the communication provider,
// then the original active alert. Resolve ties consistently in concurrent callbacks.
static void reconcileNotices(UNUserNotificationCenter *center, NSArray<UNNotification *> *items) {
    NSMutableDictionary<NSArray *, UNNotification *> *winners = [NSMutableDictionary dictionary];
    NSMutableArray *redundant = [NSMutableArray array], *originals = nil;
    NSMutableDictionary *providers = nil;
    for (UNNotification *item in items) {
        UNNotificationRequest *r = item.request;
        if (!r.identifier.length) continue;
        NSArray *identity = verifiedComparisonIdentity(r);
        if (!identity) {
            NSArray *provider = remoteRequest(r) ? providerIdentityForContent(r.content) : nil;
            if (provider) {
                if (!providers) providers = [NSMutableDictionary dictionary];
                NSMutableArray *candidates = providers[provider];
                if (!candidates) providers[provider] = candidates = [NSMutableArray array];
                [candidates addObject:r];
                continue;
            }
            NSArray *original = originalSystemIdentity(r);
            if (original) {
                if (!originals) originals = [NSMutableArray array];
                [originals addObject:@[original,r.identifier]];
            }
            continue;
        }
        UNNotification *priorItem = winners[identity];
        UNNotificationRequest *old = priorItem.request;
        if (!old) { winners[identity] = item; continue; }
        if ([old.identifier isEqual:r.identifier]) continue;
        int rank = remoteRequest(r) ? 2 : 0, prior = remoteRequest(old) ? 2 : 0;
        if ([r.content.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES]) rank += 4;
        if ([old.content.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES]) prior += 4;
        if (@available(iOS 15, *)) {
            rank += r.content.interruptionLevel != UNNotificationInterruptionLevelPassive;
            prior += old.content.interruptionLevel != UNNotificationInterruptionLevelPassive;
        }
        NSComparisonResult order = [item.date compare:priorItem.date];
        if (order == NSOrderedSame) order = [r.identifier compare:old.identifier];
        BOOL replace = rank > prior || (rank == prior && order == NSOrderedAscending);
        [redundant addObject:replace ? old.identifier : r.identifier];
        if (replace) winners[identity] = item;
    }
    for (NSArray *original in originals) {
        UNNotification *winner = winners[original[0]];
        if (winner && ![winner.request.identifier isEqual:original[1]]) [redundant addObject:original[1]];
    }
    for (NSArray *identity in providers) {
        UNNotificationRequest *local = [winners[identity] request];
        if (!local || !actionableLocal(local)) continue;
        NSArray *candidates = providers[identity];
        for (UNNotificationRequest *provider in candidates) {
            if ([local.identifier isEqual:provider.identifier]) continue;
            if (preferProvider(provider.content, local.content)) {
                [redundant addObject:local.identifier];
                break;
            }
            // One local cannot disambiguate two independent provider deliveries.
            if (candidates.count == 1) [redundant addObject:provider.identifier];
        }
    }
    if (redundant.count) [center removeDeliveredNotificationsWithIdentifiers:redundant];
}

// A raw push arriving just after the local may never invoke the extension.
// Check the delivered list once per burst while the app still has execution time.
static void reconcileAfterLocal(UNUserNotificationCenter *center) {
    static NSHashTable *scheduled;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ scheduled = [NSHashTable weakObjectsHashTable]; });
    @synchronized (scheduled) {
        if ([scheduled containsObject:center]) return;
        [scheduled addObject:center];
    }
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 300 * NSEC_PER_MSEC), dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
        @synchronized (scheduled) { [scheduled removeObject:center]; }
        [center getDeliveredNotificationsWithCompletionHandler:^(NSArray *items){ reconcileNotices(center,items); }];
    });
}

// The public intent has no flag distinguishing a decoded sender photo from initials.
static char TGRealSenderPhoto;
static UNNotificationContent *markSenderPhoto(UNNotificationContent *provided, INSendMessageIntent *intent) {
    if (!provided || !objc_getAssociatedObject(intent, &TGRealSenderPhoto)) return provided;
    UNMutableNotificationContent *marked = [provided mutableCopy];
    NSMutableDictionary *info = [provided.userInfo mutableCopy] ?: [NSMutableDictionary dictionary];
    info[@"TeleGraphHasSenderPhoto"] = @YES;
    marked.userInfo = info;
    return marked;
}

@interface TGNotificationPresentation : NSObject
+ (NSArray *)replyIdentityForRequest:(UNNotificationRequest *)request;
+ (void)registerReplies:(NSString *)reply send:(NSString *)send carPlay:(BOOL)carPlay;
+ (BOOL)consumeDeletionPush:(NSDictionary *)info fetchCompletion:(void (^)(NSUInteger))completion;
+ (void)removeDeletedForAccount:(NSNumber *)account peer:(NSNumber *)peer messages:(NSArray *)messages;
+ (void)reconcileDelivered;
+ (NSInteger)foregroundOptionsForRepeat:(UNNotificationRequest *)request;
+ (void)postLocal:(UNNotificationRequest *)request center:(UNUserNotificationCenter *)center
        completion:(void (^)(NSError *))completion;
+ (void)clearLocalPrefix:(NSString *)prefix center:(UNUserNotificationCenter *)center;
+ (NSData *)avatarData:(NSData *)photo name:(NSString *)name sender:(NSString *)sender;
+ (INSendMessageIntent *)intentForContent:(UNNotificationContent *)content account:(NSString *)account
                                    peer:(NSString *)peer sender:(NSString *)sender photo:(NSData *)photo
                            conversation:(NSString *)conversation;
+ (UNNotificationContent *)decorateContent:(UNNotificationContent *)content account:(NSString *)account
                                      peer:(NSString *)peer sender:(NSString *)sender photo:(NSData *)photo
                              conversation:(NSString *)conversation;
@end

@implementation TGNotificationPresentation

+ (NSArray *)replyIdentityForRequest:(UNNotificationRequest *)request {
    NSString *category = request.content.categoryIdentifier;
    BOOL telegraph = [category isEqual:@"TeleGraphReply"] || [category isEqual:@"TeleGraphMessage"];
    if (!remoteRequest(request)) return telegraph ? deliveredIdentity(request) : nil;
    NSDictionary *info = request.content.userInfo;
    NSDictionary *aps = [info[@"aps"] isKindOfClass:NSDictionary.class] ? info[@"aps"] : nil;
    if (!telegraph || aps[@"category"]) return providerIdentityForContent(request.content);
    return deliveredIdentity(request);
}

+ (void)registerReplies:(NSString *)reply send:(NSString *)send carPlay:(BOOL)carPlay {
    UNTextInputNotificationAction *action = [UNTextInputNotificationAction
        actionWithIdentifier:@"TeleGraphInlineReply" title:reply options:UNNotificationActionOptionAuthenticationRequired
        textInputButtonTitle:send textInputPlaceholder:reply];
    NSMutableSet *categories = [NSMutableSet setWithObject:[UNNotificationCategory categoryWithIdentifier:@"TeleGraphReply"
        actions:@[action] intentIdentifiers:@[] options:0]];
    for (NSString *identifier in @[@"r", @"m", @"gr", @"gm"]) {
        [categories addObject:[UNNotificationCategory categoryWithIdentifier:identifier
            actions:@[action] intentIdentifiers:@[] options:0]];
    }
    if (carPlay) {
        for (NSString *identifier in @[@"TeleGraphMessage", @"TeleGraphReadOnly"]) {
            [categories addObject:[UNNotificationCategory categoryWithIdentifier:identifier
                actions:[identifier isEqual:@"TeleGraphMessage"] ? @[action] : @[]
                intentIdentifiers:@[@"INSearchForMessagesIntent"] options:UNNotificationCategoryOptionAllowInCarPlay]];
        }
    }
    [UNUserNotificationCenter.currentNotificationCenter setNotificationCategories:categories];
}

+ (NSInteger)foregroundOptionsForRepeat:(UNNotificationRequest *)request {
    NSDictionary *info = request.content.userInfo;
    BOOL replaced = [info[@"TeleGraphReplacedDelivered"] isEqual:@YES];
    if ((!remoteRequest(request) && ![info[@"TeleGraphLocalExactReplacement"] isEqual:@YES]) ||
        (!replaced && ![info[@"TeleGraphQuietRepeat"] isEqual:@YES]) ||
        request.content.sound || (!deliveredIdentity(request) && !(remoteRequest(request) && providerIdentityForContent(request.content)))) return -1;
    if (@available(iOS 15, *)) if (request.content.interruptionLevel != UNNotificationInterruptionLevelPassive) return -1;
    return replaced ? UNNotificationPresentationOptionList : 0;
}

+ (BOOL)consumeDeletionPush:(NSDictionary *)info fetchCompletion:(void (^)(NSUInteger))completion {
    NSArray *route = deletedPushRoute(info);
    if (!route) return NO;
    removeDeleted(route[0], route[1], route[2], UNUserNotificationCenter.currentNotificationCenter, completion);
    return YES;
}

+ (void)removeDeletedForAccount:(NSNumber *)account peer:(NSNumber *)peer messages:(NSArray *)messages {
    if (positiveID(account) && messages.count)
        removeDeleted(account, peer, messages, UNUserNotificationCenter.currentNotificationCenter, nil);
}

+ (void)reconcileDelivered {
    UNUserNotificationCenter *center = UNUserNotificationCenter.currentNotificationCenter;
    [center getDeliveredNotificationsWithCompletionHandler:^(NSArray *items) { reconcileNotices(center, items); }];
}

+ (void)postLocal:(UNNotificationRequest *)request center:(UNUserNotificationCenter *)center
        completion:(void (^)(NSError *))completion {
    NSArray *identity = deliveredIdentity(request);
    if (!identity) { [center addNotificationRequest:request withCompletionHandler:completion]; return; }
    // A missing callback or an absent remote must never swallow the only local notification.
    NSObject *guard = [NSObject new];
    __block BOOL done = NO;
    void (^submit)(BOOL,BOOL) = ^(BOOL duplicate, BOOL originalVisible) {
        @synchronized (guard) { if (done) return; done = YES; }
        if (duplicate) { if (completion) completion(nil); return; }
        __weak UNUserNotificationCenter *weakCenter = center;
        if (!originalVisible) {
            [center addNotificationRequest:request withCompletionHandler:^(NSError *error) {
                UNUserNotificationCenter *acceptedCenter = weakCenter;
                if (!error && acceptedCenter) reconcileAfterLocal(acceptedCenter);
                if (completion) completion(error);
            }];
            return;
        }
        UNMutableNotificationContent *local = [request.content mutableCopy];
        local.sound = nil;
        if (@available(iOS 15, *)) local.interruptionLevel = UNNotificationInterruptionLevelPassive;
        NSMutableDictionary *markers = [local.userInfo mutableCopy];
        markers[@"TeleGraphLocalExactReplacement"] = @YES;
        markers[@"TeleGraphReplacedDelivered"] = @YES;
        local.userInfo = markers;
        UNNotificationRequest *updated = [UNNotificationRequest requestWithIdentifier:request.identifier content:local trigger:nil];
        [center addNotificationRequest:updated withCompletionHandler:^(NSError *error) {
            // Success accepts the request, but the system may not display it yet.
            // Remove the original only if a fresh OS snapshot contains both cards.
            UNUserNotificationCenter *acceptedCenter = weakCenter;
            if (!error && acceptedCenter) {
                [acceptedCenter getDeliveredNotificationsWithCompletionHandler:^(NSArray *items){ reconcileNotices(acceptedCenter,items); }];
                reconcileAfterLocal(acceptedCenter);
            }
            if (completion) completion(error);
        }];
    };
    [center getDeliveredNotificationsWithCompletionHandler:^(NSArray *items) {
        BOOL originalVisible = NO;
        for (UNNotification *item in items) {
            if (!remoteRequest(item.request)) {
                UNNotificationRequest *old = item.request;
                if ([old.identifier isEqual:request.identifier] && [identity isEqual:deliveredIdentity(old)]) {
                    // Replayed updates on resume can submit the same active card
                    // twice. Allow an edit, category change or better photo silently.
                    if ([old.content.title isEqual:request.content.title] && [old.content.body isEqual:request.content.body] &&
                        [old.content.categoryIdentifier isEqual:request.content.categoryIdentifier] &&
                        (hasSenderPhoto(old.content) || !hasSenderPhoto(request.content))) {
                        submit(YES,NO); return;
                    }
                    originalVisible = YES;
                }
                continue;
            }
            if ([identity isEqual:verifiedComparisonIdentity(item.request)]) { submit(YES,NO); return; }
            if (actionableLocal(request) && [identity isEqual:providerIdentityForContent(item.request.content)]) {
                if (preferProvider(item.request.content,request.content)) { submit(YES,NO); return; }
                originalVisible = YES;
            } else if ([identity isEqual:originalSystemIdentity(item.request)]) originalVisible = YES;
        }
        submit(NO,originalVisible);
    }];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 50 * NSEC_PER_MSEC), dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
        submit(NO,NO);
    });
}

+ (void)clearLocalPrefix:(NSString *)prefix center:(UNUserNotificationCenter *)center {
    [center getDeliveredNotificationsWithCompletionHandler:^(NSArray *items) {
        NSMutableArray *ids = [NSMutableArray array];
        for (UNNotification *item in items)
            if (!remoteRequest(item.request) && [item.request.identifier hasPrefix:prefix]) [ids addObject:item.request.identifier];
        if (ids.count) [center removeDeliveredNotificationsWithIdentifiers:ids];
    }];
}

+ (NSData *)avatarData:(NSData *)photo name:(NSString *)name sender:(NSString *)sender {
    return [self avatarData:photo name:name sender:sender decoded:NULL];
}

+ (NSData *)avatarData:(NSData *)photo name:(NSString *)name sender:(NSString *)sender decoded:(BOOL *)decoded {
    // Bound both compressed input and decoded output. Corrupt/oversized/missing photos
    // use a presentation-only placeholder; they never become a profile photo in storage.
    if (photo.length && photo.length <= 512 * 1024) {
        CGImageSourceRef source = CGImageSourceCreateWithData((__bridge CFDataRef)photo,
            (__bridge CFDictionaryRef)@{(id)kCGImageSourceShouldCache: @NO});
        if (source) {
            CGImageRef image = CGImageSourceCreateThumbnailAtIndex(source, 0, (__bridge CFDictionaryRef)@{
                (id)kCGImageSourceCreateThumbnailFromImageAlways: @YES,
                (id)kCGImageSourceCreateThumbnailWithTransform: @YES,
                (id)kCGImageSourceThumbnailMaxPixelSize: @128,
                (id)kCGImageSourceShouldCacheImmediately: @YES});
            CFRelease(source);
            if (image) {
                NSData *result = UIImagePNGRepresentation([UIImage imageWithCGImage:image]);
                CGImageRelease(image);
                if (result.length) {
                    if (decoded) *decoded = YES;
                    os_log_info(TGNoticeLog(), "avatar: thumbnail decoded");
                    return result;
                }
            }
        }
    }
    os_log_info(TGNoticeLog(), "avatar: initials");
    // Same seven gradients/id rule as tg_ascii.default_avatar. This NSData exists only
    // inside the intent; users with no photo remain photo-less in every model/cache.
    static const unsigned colours[][2] = {{0xFF845E,0xD45246},{0xFEBB5B,0xF68136},{0xB694F9,0x6C61DF},
        {0x9AD164,0x46BA43},{0x5BCBE3,0x359AD4},{0x5CAFFA,0x408ACF},{0xFF8AAC,0xD95574}};
    long long identifier = sender.longLongValue;
    if (identifier <= -1000000000000LL) identifier = -identifier - 1000000000000LL;
    NSUInteger index = llabs(identifier) % 7;
    NSMutableArray<NSString *> *words = [NSMutableArray array];
    for (NSString *word in [name componentsSeparatedByCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet]) {
        if (!word.length) continue;
        unichar first = [word characterAtIndex:0];
        if ([NSCharacterSet.alphanumericCharacterSet characterIsMember:first] || first > 127) [words addObject:word];
    }
    NSString *(^initial)(NSString *) = ^NSString *(NSString *word) {
        return [word substringWithRange:[word rangeOfComposedCharacterSequenceAtIndex:0]];
    };
    NSString *letters = words.count ? initial(words.firstObject) : @"?";
    if (words.count > 1) letters = [letters stringByAppendingString:initial(words.lastObject)];
    letters = letters.uppercaseString;
    UIGraphicsImageRendererFormat *format = [UIGraphicsImageRendererFormat defaultFormat];
    format.scale = 1; format.opaque = YES;
    UIGraphicsImageRenderer *renderer = [[UIGraphicsImageRenderer alloc] initWithSize:CGSizeMake(128,128) format:format];
    return [renderer PNGDataWithActions:^(UIGraphicsImageRendererContext *context) {
        CGFloat components[8];
        for (int stop = 0; stop < 2; ++stop) {
            unsigned colour = colours[index][stop];
            components[stop*4] = ((colour >> 16) & 255) / 255.0;
            components[stop*4+1] = ((colour >> 8) & 255) / 255.0;
            components[stop*4+2] = (colour & 255) / 255.0;
            components[stop*4+3] = 1;
        }
        CGColorSpaceRef space = CGColorSpaceCreateDeviceRGB();
        CGGradientRef gradient = CGGradientCreateWithColorComponents(space, components, NULL, 2);
        CGContextDrawLinearGradient(context.CGContext, gradient, CGPointZero, CGPointMake(0,128), 0);
        CGGradientRelease(gradient); CGColorSpaceRelease(space);
        NSDictionary *attributes = @{NSFontAttributeName: [UIFont systemFontOfSize:words.count > 1 ? 48 : 54 weight:UIFontWeightMedium],
                                     NSForegroundColorAttributeName: UIColor.whiteColor};
        CGSize size = [letters sizeWithAttributes:attributes];
        // Uppercasing a single grapheme can produce several wide letters.
        // Leave an inset for the circular crop and keep ordinary initials at 1:1.
        CGFloat scale = 112 / MAX(112, MAX(size.width, size.height));
        CGContextTranslateCTM(context.CGContext, 64, 64);
        CGContextScaleCTM(context.CGContext, scale, scale);
        [letters drawAtPoint:CGPointMake(-size.width/2, -size.height/2) withAttributes:attributes];
    }];
}

+ (INSendMessageIntent *)intentForContent:(UNNotificationContent *)content account:(NSString *)account
                                    peer:(NSString *)peer sender:(NSString *)sender photo:(NSData *)photo
                            conversation:(NSString *)conversation {
    if (!sender.length || !account.length || !content.title.length) return nil;
    NSString *identity = [NSString stringWithFormat:@"%@:%@", account, sender];
    BOOL decoded = NO;
    NSData *encoded = [self avatarData:photo name:content.title sender:sender decoded:&decoded];
    INImage *image = encoded.length ? [INImage imageWithImageData:encoded] : nil;
    os_log_info(TGNoticeLog(), "avatar: intent image available=%{public}d", image != nil);
    NSPersonNameComponents *name = [NSPersonNameComponents new];
    name.nickname = content.title;
    INPersonHandle *handle = [[INPersonHandle alloc] initWithValue:identity type:INPersonHandleTypeUnknown];
    INPerson *person = [[INPerson alloc] initWithPersonHandle:handle nameComponents:name displayName:content.title
        image:image contactIdentifier:nil customIdentifier:identity isMe:NO suggestionType:INPersonSuggestionTypeNone];
    INSpeakableString *group = conversation.length ? [[INSpeakableString alloc] initWithSpokenPhrase:conversation] : nil;
    INSendMessageIntent *intent = [[INSendMessageIntent alloc] initWithRecipients:nil
        outgoingMessageType:INOutgoingMessageTypeOutgoingMessageText content:content.body speakableGroupName:group
        conversationIdentifier:[NSString stringWithFormat:@"%@:%@", account, peer]
        serviceName:@"TeleGraph" sender:person attachments:nil];
    // In addition to INPerson.image, bind the image to the sender parameter, as the
    // official Telegram iOS client does. A group's own photo must not replace it.
    if (image) [intent setImage:image forParameterNamed:@"sender"];
    if (image && decoded) objc_setAssociatedObject(intent, &TGRealSenderPhoto, @YES, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    return intent;
}

+ (UNNotificationContent *)decorateContent:(UNNotificationContent *)content account:(NSString *)account
                                      peer:(NSString *)peer sender:(NSString *)sender photo:(NSData *)photo
                              conversation:(NSString *)conversation {
    INSendMessageIntent *intent = [self intentForContent:content account:account peer:peer sender:sender photo:photo conversation:conversation];
    if (!intent) return content;
    INInteraction *interaction = [[INInteraction alloc] initWithIntent:intent response:nil];
    interaction.direction = INInteractionDirectionIncoming;
    // Donation is best effort. Do not hold up or lose the alert waiting for Siri.
    [interaction donateInteractionWithCompletion:nil];
    return markSenderPhoto([content contentByUpdatingWithProvider:intent error:nil], intent) ?: content;
}
@end
