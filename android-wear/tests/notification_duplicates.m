// The product extension receives real UNMutableNotificationContent and real Siri intents.
// Only the transport, delivered snapshot and system-provider callback use synthetic doubles.
#define main avatar_suite_main
#import "notification_avatars.m"
#undef main
#ifndef QA_RECENT
#define QA_RECENT QA_REVISED
#endif

@interface QAPushTrigger : NSObject @end
@implementation QAPushTrigger
- (BOOL)isKindOfClass:(Class)c { return c == UNPushNotificationTrigger.class || [super isKindOfClass:c]; }
@end
@interface QARequest : NSObject
@property(copy) NSString *identifier;
@property(strong) UNNotificationContent *content;
@property(strong) id trigger;
@end
@implementation QARequest @end
@interface QANotice : NSObject
@property(strong) UNNotificationRequest *request;
@property(strong) NSDate *date;
@end
@implementation QANotice @end

@interface QACenter : NSObject
@property(strong) NSMutableDictionary *cards;
@property(strong) NSMutableSet *removed;
@property BOOL holdQuery;
@property BOOL rejectLocal, delayLocalVisibility;
@property(strong) NSMutableArray *pendingReads;
@end
@implementation QACenter
- (instancetype)init { if ((self = [super init])) { _cards = [NSMutableDictionary dictionary]; _removed = [NSMutableSet set]; } return self; }
- (NSArray *)snapshot { @synchronized (self) { return self.cards.allValues; } }
- (void)getDeliveredNotificationsWithCompletionHandler:(void (^)(NSArray *))completion {
    if (self.pendingReads) [self.pendingReads addObject:[completion copy]];
    else if (!self.holdQuery) completion(self.snapshot);
}
- (void)removeDeliveredNotificationsWithIdentifiers:(NSArray *)ids { @synchronized (self) { [self.removed addObjectsFromArray:ids]; [self.cards removeObjectsForKeys:ids]; } }
- (void)addNotificationRequest:(UNNotificationRequest *)r withCompletionHandler:(void (^)(NSError *))completion {
    if (!r.trigger && (self.rejectLocal || self.delayLocalVisibility)) {
        if (completion) completion(self.rejectLocal ? [NSError errorWithDomain:@"QA" code:1 userInfo:nil] : nil);
        return;
    }
    QANotice *n = [QANotice new]; n.request = r; n.date = NSDate.date;
    @synchronized (self) { self.cards[r.identifier] = n; }
    if (completion) completion(nil);
}
@end
@interface QADuplicates : QAService
@property(strong) QACenter *center;
@end
@implementation QADuplicates
- (UNUserNotificationCenter *)noticeCenter { return (id)self.center; }
@end

static NSDictionary *sample(int account, int peer, int message, NSString *key) {
    return @{@"aps": @{@"mutable-content": @1, @"alert": @{@"loc-key":key, @"loc-args": @[@"QA", @"Room"]}},
        @"user_id": @(account), @"channel_id": @(peer), @"chat_from_id": @42, @"msg_id": @(message)};
}
static QARequest *request(NSString *ident, UNNotificationContent *content, BOOL remote) {
    QARequest *r = [QARequest new]; r.identifier = ident; r.content = content;
    r.trigger = remote ? [QAPushTrigger new] : nil;
    return r;
}
static UNNotificationContent *remote(QADuplicates *s, NSString *identifier, NSDictionary *info) {
    UNMutableNotificationContent *c = [UNMutableNotificationContent new]; c.userInfo = info;
    c.title = @"QA"; c.body = @"Same synthetic text"; c.sound = UNNotificationSound.defaultSound;
    if (@available(iOS 15, *)) c.interruptionLevel = UNNotificationInterruptionLevelActive;
    __block UNNotificationContent *result;
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    [s didReceiveNotificationRequest:(id)request(identifier,c,YES) withContentHandler:^(UNNotificationContent *value) {
        CHECK(!result); result = value;
        [s.center addNotificationRequest:(id)request(identifier,value,YES) withCompletionHandler:nil];
        dispatch_semaphore_signal(done);
    }];
    CHECK(dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 2*NSEC_PER_SEC)) == 0);
    return result;
}
static void localPhoto(QADuplicates *s, NSArray *identity, BOOL photo) {
    UNMutableNotificationContent *c = [UNMutableNotificationContent new]; c.title = @"QA"; c.body = @"Same synthetic text";
    c.userInfo = photo ? @{@"TeleGraphLocalMessage":identity,@"TeleGraphHasSenderPhoto":@YES} : @{@"TeleGraphLocalMessage":identity}; c.sound = UNNotificationSound.defaultSound; c.categoryIdentifier = @"TeleGraphReply";
    NSString *ident = [@"tgas-msg-" stringByAppendingString:[identity componentsJoinedByString:@":"]];
    UNNotificationRequest *r = [UNNotificationRequest requestWithIdentifier:ident content:c trigger:nil];
#if QA_REVISED
    [TGNotificationPresentation postLocal:r center:(id)s.center completion:^(NSError *e) { CHECK(e == nil); }];
#else
    [s.center addNotificationRequest:r withCompletionHandler:nil];
#endif
}
static void local(QADuplicates *s, NSArray *identity) { localPhoto(s,identity,NO); }
static QADuplicates *service(void) {
    QADuplicates *s = [QADuplicates new]; s.center = [QACenter new]; return s;
}
static void reconcile(QADuplicates *s) {
#if QA_REVISED
    reconcileNotices((id)s.center,s.center.snapshot);
#endif
}
static void count(QADuplicates *s, int revised, int original) {
    CHECK((int)s.center.snapshot.count == (QA_REVISED ? revised : original));
}
#if QA_REVISED
static BOOL showsReplacement(UNNotificationRequest *r) {
#if QA_RECENT
    return [TGNotificationPresentation foregroundOptionsForRepeat:r] == UNNotificationPresentationOptionList;
#else
    return [TGNotificationPresentation isQuietReplacement:r];
#endif
}
#endif
#if QA_ACTIONS
#ifndef QA_PROVIDER_BASELINE
#define QA_PROVIDER_BASELINE 0
#endif
#ifndef QA_RAW_BASELINE
#define QA_RAW_BASELINE 0
#endif
// Simulate the OS presenting an individual APNs payload without invoking the NSE.
static void insertCategory(QADuplicates *s, NSString *tag, NSDictionary *info, NSString *actual) {
    UNMutableNotificationContent *content = [UNMutableNotificationContent new];
    content.userInfo = info; content.title = @"QA"; content.body = @"Same synthetic text";
    content.categoryIdentifier = actual ?: @"";
    content.sound = UNNotificationSound.defaultSound;
    [s.center addNotificationRequest:(id)request(tag,content,YES) withCompletionHandler:nil];
}

static void insertRaw(QADuplicates *s, NSString *tag, NSDictionary *info) {
    insertCategory(s,tag,info,info[@"aps"][@"category"]);
}

static NSDictionary *withoutMutable(NSDictionary *info) {
    NSMutableDictionary *outer = [info mutableCopy], *aps = [info[@"aps"] mutableCopy];
    [aps removeObjectForKey:@"mutable-content"]; outer[@"aps"] = aps;
    return outer;
}

// A provider category can accompany an already-localized alert. This fixture
// deliberately has no loc-key, and uses no data from the observed iPhone.
static NSDictionary *providerPayload(NSString *category, int account, int peer, int message, BOOL mutable) {
    BOOL group = [category hasPrefix:@"g"];
    NSMutableDictionary *aps = [@{@"category":category,@"alert":@{@"title":@"QA",@"body":@"Synthetic"}} mutableCopy];
    if (mutable) aps[@"mutable-content"] = @1;
    return @{@"aps":aps,@"user_id":@(account),group ? @"chat_id" : @"from_id":@(peer),@"msg_id":@(message)};
}
static void providerLocalCards(void) {
    const BOOL revised = !QA_PROVIDER_BASELINE;
    for (NSString *category in @[@"r",@"m",@"gr",@"gm"]) {
        BOOL group = [category hasPrefix:@"g"];
        NSArray *identity = @[@7,group ? @(-42) : @42,@11];
        NSArray *different = @[@7,identity[1],@12];
        NSString *localID = [@"tgas-msg-" stringByAppendingString:[identity componentsJoinedByString:@":"]];
        NSString *thirdID = [@"tgas-msg-" stringByAppendingString:[different componentsJoinedByString:@":"]];
        NSDictionary *raw = providerPayload(category,7,42,11,NO);
        QADuplicates *s = service();
        local(s,different); insertRaw(s,@"provider",raw); local(s,identity);
        CHECK(s.center.snapshot.count == (revised ? 2 : 3) && s.center.cards[thirdID]);
        CHECK(s.center.cards[@"provider"] && (!revised || !s.center.cards[localID]));
        s=service(); local(s,different); local(s,identity); insertRaw(s,@"provider",raw);
        CHECK(s.center.snapshot.count==3); reconcile(s);
        CHECK(s.center.snapshot.count==(revised ? 2 : 3) && s.center.cards[thirdID] && s.center.cards[@"provider"]);
        if (revised) CHECK([[TGNotificationPresentation replyIdentityForRequest:[s.center.cards[@"provider"] request]] isEqual:identity]);
        // The richer actionable local wins against an unprocessed provider.
        s=service(); insertRaw(s,@"provider",raw); localPhoto(s,identity,YES);
        CHECK(s.center.snapshot.count==(revised ? 1 : 2) && s.center.cards[localID]);
        if (revised) {
            UNNotificationRequest *winner=[s.center.cards[localID] request];
            CHECK(winner.content.userInfo[@"TeleGraphHasSenderPhoto"] && showsReplacement(winner));
        }
        s=service(); localPhoto(s,identity,YES);
        insertRaw(s,@"one-ambiguous-push",raw); insertRaw(s,@"other-ambiguous-push",raw);
        reconcile(s); UNNotificationRequest *keptLocal=[s.center.cards[localID] request];
        CHECK(s.center.snapshot.count==3 && keptLocal.content.userInfo[@"TeleGraphHasSenderPhoto"]);
        s=service(); localPhoto(s,identity,YES); insertRaw(s,@"provider",raw);
        NSMutableDictionary *readEvent=[raw mutableCopy];readEvent[@"max_id"]=@11;insertRaw(s,@"read-event",readEvent);
        reconcile(s); CHECK(s.center.snapshot.count==(revised ? 2 : 3) && s.center.cards[localID] && s.center.cards[@"read-event"]);
        // While running, the one-shot post-local check picks up a later system push.
        if (revised && [category isEqual:@"r"]) {
            s=service(); local(s,identity); insertRaw(s,@"system-after-accept",raw);
            NSDate *end=[NSDate dateWithTimeIntervalSinceNow:1.2];
            while (s.center.snapshot.count==2 && end.timeIntervalSinceNow>0) [NSThread sleepForTimeInterval:.01];
            CHECK(s.center.snapshot.count==1 && s.center.cards[@"system-after-accept"]);
        }
        NSMutableDictionary *contentOnly = [raw mutableCopy], *aps = [raw[@"aps"] mutableCopy];
        [aps removeObjectForKey:@"category"]; contentOnly[@"aps"]=aps;
        s=service(); insertCategory(s,@"system-category-only",contentOnly,category); local(s,identity);
        CHECK(s.center.snapshot.count==(revised ? 1 : 2) && s.center.cards[@"system-category-only"]);
        s=service(); local(s,identity); insertCategory(s,@"system-category-only",contentOnly,category); reconcile(s);
        CHECK(s.center.snapshot.count==(revised ? 1 : 2) && s.center.cards[@"system-category-only"]);
        NSDictionary *mutable=providerPayload(category,7,42,11,YES);
        s=service(); local(s,different); local(s,identity);
        UNNotificationContent *delivered=remote(s,@"processed",mutable);
        CHECK(s.center.cards[thirdID] && (delivered.sound==nil)==revised && s.center.snapshot.count==(revised ? 2 : 3));
        if (revised) {
            CHECK(showsReplacement((id)request(@"processed",delivered,YES)));
            CHECK([[TGNotificationPresentation replyIdentityForRequest:(id)request(@"processed",delivered,YES)] isEqual:identity]);
            CHECK(!delivered.userInfo[@"TeleGraphIndividualMessage"]);
            if (!group) CHECK(delivered.userInfo[@"TeleGraphHasSenderPhoto"]);
        }
        s=service(); delivered=remote(s,@"processed",mutable); local(s,identity);
        CHECK(s.center.snapshot.count==(revised ? 1 : 2) && s.center.cards[@"processed"] && delivered.sound);
        s=service(); remote(s,@"sole",mutable); CHECK([remote(s,@"second-push",mutable) sound]);
        reconcile(s); CHECK(s.center.snapshot.count==2);   // Provider-only remotes cannot justify each other.
        s=service(); local(s,identity);
        for (NSString *actual in @[@"",@"TeleGraphReadOnly",@"unrelated"])
            insertCategory(s,actual.length ? actual : @"empty",mutable,actual);
        NSMutableDictionary *reaction=[raw mutableCopy];reaction[@"reaction"]=@1;
        NSMutableDictionary *summary=[raw mutableCopy];summary[@"messages"]=@"11,12";
        NSMutableDictionary *hidden=[raw mutableCopy];hidden[@"p"]=@"synthetic";
        NSMutableDictionary *conflict=[raw mutableCopy];conflict[@"data"]=@{@"user_id":@8,@"custom":@{@"msg_id":@11,@"from_id":@42}};
        NSMutableDictionary *wrongKind=[raw mutableCopy];[wrongKind removeObjectForKey:group ? @"chat_id" : @"from_id"];
        wrongKind[group ? @"from_id" : @"chat_id"]=@42;
        for (NSDictionary *other in @[reaction,summary,hidden,conflict,wrongKind,providerPayload(category,8,42,11,NO),
                                     providerPayload(category,7,41,11,NO),providerPayload(category,7,42,12,NO)])
            insertRaw(s,NSUUID.UUID.UUIDString,other);
        reconcile(s);CHECK(s.center.snapshot.count==12 && s.center.cards[localID]);
    }
    if (revised) {
        QADuplicates *s=service(); NSArray *identity=@[@7,@42,@11]; localPhoto(s,identity,YES);
        NSDictionary *provider=providerPayload(@"r",7,42,11,YES);
        NSURL *url=[testRoot URLByAppendingPathComponent:@"policy.plist"];
        UNMutableNotificationContent *incoming=[UNMutableNotificationContent new];
        incoming.title=@"QA"; incoming.body=@"Synthetic"; incoming.userInfo=provider;
        incoming.sound=UNNotificationSound.defaultSound; deferDonation=YES;
        __block NSUInteger callbacks=0;
        [s didReceiveNotificationRequest:(id)request(@"policy-change",incoming,YES) withContentHandler:^(UNNotificationContent *value) {
            callbacks++; CHECK(!value.categoryIdentifier.length && !value.userInfo[@"TeleGraphReplacedDelivered"]);
            CHECK(![value.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES]);
        }];
        CHECK(heldDonation && !callbacks);
        [@{@"accounts":@[]} writeToURL:url atomically:YES];
        heldDonation(nil); heldDonation=nil; deferDonation=NO;
        [s serviceExtensionTimeWillExpire]; CHECK(callbacks==1 && s.center.cards[@"tgas-msg-7:42:11"]);
        [@{@"accounts":@[@7,@8]} writeToURL:url atomically:YES];
    }
    printf("provider_categories=4 raw_then_local=%d local_then_raw_after_reconcile=%d local_then_mutable_before_handler_returns=%d mutable_then_local=%d richer_local_retained=1 other_message_retained=1 two_uncorroborated_providers=2 privacy_conflict_and_distinct_controls=11\n",revised?1:2,revised?1:2,revised?1:2,revised?1:2);
}
static void originalSystemCards(NSDictionary *msg, NSArray *identity) {
    QADuplicates *s = service();
    NSDictionary *raw = withoutMutable(msg);
    insertRaw(s,@"raw",raw);
    CHECK(![TGNotificationPresentation replyIdentityForRequest:[s.center.cards[@"raw"] request]]);
    UNNotificationContent *next = remote(s,@"enhanced",msg);
    NSUInteger rawFirst = s.center.snapshot.count;
    CHECK([TGNotificationPresentation replyIdentityForRequest:(id)request(@"enhanced",next,YES)]);
    s=service(); remote(s,@"enhanced",msg); insertRaw(s,@"raw",raw);
    NSUInteger beforeReturn = s.center.snapshot.count;
    reconcile(s); NSUInteger afterReturn = s.center.snapshot.count;
    CHECK(s.center.cards[@"enhanced"]);
    s=service();insertRaw(s,@"raw",raw);local(s,identity);reconcile(s);
    NSUInteger rawLocal=s.center.snapshot.count;CHECK(s.center.cards[@"tgas-msg-7:-1000000000099:11"]);
    UNNotificationRequest *upgraded = [s.center.cards[@"tgas-msg-7:-1000000000099:11"] request];
    CHECK([[TGNotificationPresentation replyIdentityForRequest:upgraded] isEqual:identity]);
    CHECK((upgraded.content.sound == nil) == !QA_RAW_BASELINE);
    for (NSNumber *failing in @[@YES,@NO]) {
        s=service();insertRaw(s,@"still-visible",raw);
        s.center.rejectLocal=failing.boolValue;s.center.delayLocalVisibility=!failing.boolValue;
        __block NSUInteger callbacks=0;
        [TGNotificationPresentation postLocal:upgraded center:(id)s.center completion:^(NSError *error) {
            callbacks++; CHECK((error!=nil)==failing.boolValue);
        }];
        CHECK(callbacks==1 && s.center.cards[@"still-visible"] && s.center.snapshot.count==1);
    }
    s=service();insertRaw(s,@"only-raw",raw);reconcile(s);CHECK(s.center.cards[@"only-raw"]);
    // Reopening, replying or clearing the old card must not pre-authorize deleting another one.
    [s.center removeDeliveredNotificationsWithIdentifiers:@[@"only-raw"]];
    next=remote(s,@"new-only",msg);CHECK(next.sound && s.center.snapshot.count==1);
    s=service(); remote(s,@"one",msg);
    NSMutableDictionary *edited = [raw mutableCopy]; edited[@"edit_date"] = @1;
    for (NSDictionary *other in @[withoutMutable(sample(8,99,11,@"CHAT_MESSAGE_TEXT")),
        withoutMutable(sample(7,98,11,@"CHAT_MESSAGE_TEXT")),withoutMutable(sample(7,99,12,@"CHAT_MESSAGE_TEXT")),
        withoutMutable(sample(7,99,11,@"CHAT_MESSAGE_PHOTOS")),withoutMutable(sample(7,99,11,@"CHAT_REACT_TEXT")),
        withoutMutable(sample(7,99,11,@"CHAT_MESSAGE_NOTEXT")),edited,msg]) {
        insertRaw(s,NSUUID.UUID.UUIDString,other);
    }
    reconcile(s);CHECK(s.center.snapshot.count==9);
    s=service(); remote(s,@"individual",msg);
    for (NSString *field in @[@"edit_date",@"schedule",@"messages",@"max_id",@"grouped_id"]) {
        NSMutableDictionary *event=[msg mutableCopy]; event[field]=@1;
        remote(s,field,event);
    }
    reconcile(s);NSUInteger preserved=s.center.snapshot.count;
    printf("individual_plus_five_qualified_events=%lu\n",(unsigned long)preserved);
    CHECK(preserved==(QA_RAW_BASELINE ? 1 : 6));
    s=service(); remote(s,@"provider-slot",msg);
    deferDonation=YES;
    UNMutableNotificationContent *incoming=[UNMutableNotificationContent new];
    incoming.title=@"QA";incoming.body=@"Synthetic";incoming.userInfo=msg;incoming.sound=UNNotificationSound.defaultSound;
    dispatch_semaphore_t completed=dispatch_semaphore_create(0);
    [s didReceiveNotificationRequest:(id)request(@"repeat-late",incoming,YES) withContentHandler:^(UNNotificationContent *value) {
        [s.center addNotificationRequest:(id)request(@"repeat-late",value,YES) withCompletionHandler:nil];
        dispatch_semaphore_signal(completed);
    }];
    CHECK(heldDonation);
    insertRaw(s,@"provider-slot",withoutMutable(sample(7,99,12,@"CHAT_MESSAGE_TEXT")));
    heldDonation(nil);heldDonation=nil;deferDonation=NO;
    CHECK(dispatch_semaphore_wait(completed,dispatch_time(DISPATCH_TIME_NOW,2*NSEC_PER_SEC))==0);
    BOOL keptNewer=s.center.cards[@"provider-slot"]!=nil;
    printf("changed_request_identifier_keeps_different_message=%d\n",keptNewer);
    CHECK(keptNewer == !QA_RAW_BASELINE);
    printf("raw_then_nse=%lu nse_then_raw_before_return=%lu after_return=%lu raw_local=%lu legitimate_and_uncertain_preserved=8 sole_notice_after_reply=1 failed_or_delayed_acceptance_preserves_original=2\n",(unsigned long)rawFirst,(unsigned long)beforeReturn,(unsigned long)afterReturn,(unsigned long)rawLocal);
#if QA_RAW_BASELINE
    CHECK(rawFirst==2 && beforeReturn==2 && afterReturn==2 && rawLocal==2);
#else
    CHECK(rawFirst==1 && beforeReturn==2 && afterReturn==1 && rawLocal==1);
#endif
}
#endif
static void run(void) {
    method_setImplementation(class_getInstanceMethod(INInteraction.class,@selector(donateInteractionWithCompletion:)),
        method_getImplementation(class_getInstanceMethod(QARecord.class,@selector(donateInteractionWithCompletion:))));
    method_setImplementation(class_getInstanceMethod(UNNotificationContent.class,@selector(contentByUpdatingWithProvider:error:)),
        method_getImplementation(class_getInstanceMethod(QARecord.class,@selector(contentByUpdatingWithProvider:error:))));
    testRoot = [[NSURL fileURLWithPath:NSTemporaryDirectory() isDirectory:YES] URLByAppendingPathComponent:NSUUID.UUID.UUIDString];
    [NSFileManager.defaultManager createDirectoryAtURL:[testRoot URLByAppendingPathComponent:@"7"] withIntermediateDirectories:YES attributes:nil error:nil];
    NSURL *policy = [testRoot URLByAppendingPathComponent:@"policy.plist"];
    [@{@"accounts":@[@7,@8]} writeToURL:policy atomically:YES];
    NSData *picture = [TGNotificationPresentation avatarData:nil name:@"QA cached image" sender:@"123"];
    [picture writeToURL:[testRoot URLByAppendingPathComponent:@"7/42.jpg"] atomically:YES];
    SEL intent = @selector(intentForContent:account:peer:sender:photo:conversation:);
    originalIntent = method_setImplementation(class_getClassMethod(TGNotificationPresentation.class,intent),
        method_getImplementation(class_getClassMethod(QARecord.class,intent)));
    NSDictionary *msg = sample(7,99,11,@"CHAT_MESSAGE_TEXT"); NSArray *identity = @[@7,@(-1000000000099LL),@11];
    QADuplicates *s = service();
    UNNotificationContent *first = remote(s,@"remote-A",msg);
    UNNotificationContent *second = remote(s,@"remote-B",msg);
    CHECK(first.sound && [lastPhoto isEqual:picture] && [lastSender isEqual:@"42"]);
    CHECK((second.sound == nil) == QA_REVISED);
    if (@available(iOS 15, *)) CHECK((second.interruptionLevel == UNNotificationInterruptionLevelPassive) == QA_REVISED);
    // No continuation, timer or reconciliation is allowed after this handler.
    count(s,1,2);
#if QA_REVISED
    CHECK(showsReplacement((id)request(@"remote-B",second,YES)));
    CHECK(!showsReplacement((id)request(@"remote-A",first,YES)));
    CHECK(s.center.cards[@"remote-B"] && !s.center.cards[@"remote-A"]);
#endif
    printf("remote_remote_cards=%lu second_alert=%d sender_photo=1\n",(unsigned long)s.center.snapshot.count,second.sound != nil);
#if QA_REVISED
    s=service(); first=remote(s,@"rich-winner",msg);
    CHECK([first.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES]);
    NSURL *cachedPhoto=[testRoot URLByAppendingPathComponent:@"7/42.jpg"];
    [@"broken" writeToURL:cachedPhoto atomically:YES encoding:NSUTF8StringEncoding error:NULL];
    second=remote(s,@"broken-image",msg);
    CHECK(!second.sound && !second.userInfo[@"TeleGraphHasSenderPhoto"] && s.center.cards[@"rich-winner"]);
    reconcile(s); count(s,1,1); CHECK(s.center.cards[@"rich-winner"]);
    [picture writeToURL:cachedPhoto atomically:YES];
    failUpdate=YES; second=remote(s,@"provider-failed",msg); failUpdate=NO;
    CHECK(!second.sound && !second.userInfo[@"TeleGraphHasSenderPhoto"] && s.center.cards[@"rich-winner"]);
    reconcile(s); count(s,1,1); CHECK(s.center.cards[@"rich-winner"]);
    puts("original_photo_kept_on_corrupt_cache_or_provider_failure=1");
#endif
    s = service(); local(s,identity); second = remote(s,@"remote-2",msg); reconcile(s); count(s,1,2);
    CHECK((second.sound == nil) == QA_REVISED && [lastPhoto isEqual:picture]);
    printf("local_remote_cards=%lu\n",(unsigned long)s.center.snapshot.count);
    s = service(); remote(s,@"remote-3",msg); local(s,identity); count(s,1,2);
    printf("remote_local_cards=%lu\n",(unsigned long)s.center.snapshot.count);
    s = service(); local(s,identity); count(s,1,1);
    s = service(); CHECK(remote(s,@"same-account-room-first",msg).sound);
    CHECK(remote(s,@"same-account-room-next",sample(7,99,12,@"CHAT_MESSAGE_TEXT")).sound);
    reconcile(s); count(s,2,2); puts("distinct_messages_same_account_and_room=2 active=2");
    s = service();
    for (int user=7;user<=8;user++) for (int m=11;m<=12;m++) {
        CHECK(remote(s,[NSString stringWithFormat:@"%d-%d",user,m],sample(user,99,m,@"CHAT_MESSAGE_TEXT")).sound);
    }
    CHECK(remote(s,@"distinct-room",sample(7,98,11,@"CHAT_MESSAGE_TEXT")).sound);
    reconcile(s); count(s,5,5); puts("two_messages_two_accounts_and_other_room=5");
    s = service(); remote(s,@"known",msg);
    NSArray *weak = @[
        @{@"aps": msg[@"aps"], @"channel_id":@99, @"msg_id":@11},
        @{@"aps":msg[@"aps"], @"user_id":@7, @"channel_id":@99},
        @{@"aps":msg[@"aps"], @"user_id":@7, @"channel_id":@99, @"msg_id":@11, @"userId":@8},
        @{@"aps":msg[@"aps"], @"user_id":@7, @"channel_id":@99, @"msg_id":@11, @"loc_key":@"CHAT_REACT_TEXT"},
        @{@"aps":@{@"alert":@{@"body":@"Same synthetic text"}}, @"user_id":@7, @"channel_id":@99, @"msg_id":@11},
        sample(7,99,11,@"CHAT_REACT_TEXT"),sample(7,99,11,@"CHAT_MESSAGE_PHOTOS"),sample(7,99,11,@"CHAT_MESSAGE_NOTEXT")
    ];
    int i=0;
    for (NSDictionary *other in weak) CHECK(remote(s,[NSString stringWithFormat:@"weak-%d",i++],other).sound);
    reconcile(s); count(s,9,9); puts("weak_and_other_event_types_kept=8");
    [@{@"accounts":@[]} writeToURL:policy atomically:YES];
    UNNotificationContent *redacted = remote(s,@"revoked",msg);
    CHECK([redacted.title isEqual:@"TeleGraph"] && redacted.sound && !redacted.userInfo[@"TeleGraphIndividualMessage"]);
    reconcile(s); count(s,10,10);
    [@{@"accounts":@[@7,@8]} writeToURL:policy atomically:YES];
    s=service(); s.center.holdQuery=YES;
    CHECK(remote(s,@"inflight-A",msg).sound);
    UNNotificationContent *late = remote(s,@"inflight-B",msg);
    int interruptions = 1 + (late.sound != nil);
    CHECK(interruptions == (QA_RECENT ? 1 : 2));
#if QA_RECENT
    CHECK([TGNotificationPresentation foregroundOptionsForRepeat:(id)request(@"inflight-B",late,YES)] == 0);
    CHECK(!late.userInfo[@"TeleGraphReplacedDelivered"]);
#endif
    s.center.holdQuery=NO; reconcile(s); count(s,1,2);
    printf("overlapping_invisible_until_delivered_alerts=%d later_cards=%lu\n",interruptions,(unsigned long)s.center.snapshot.count);
#if QA_RECENT
    // Two extension instances can run in the same process, and the callback
    // for the first system query may not have returned in either one.
    QADuplicates *other = service(); other.center = s.center; s.center.holdQuery = YES;
    CHECK(!remote(other,@"other-instance",msg).sound);
    CHECK(remote(other,@"other-message",sample(7,99,12,@"CHAT_MESSAGE_TEXT")).sound);
    CHECK(remote(other,@"other-account",sample(8,99,11,@"CHAT_MESSAGE_TEXT")).sound);
    s.center.holdQuery = NO;
#if TG_GROUP_NOTICES
    QACenter *empty = [QACenter new];
    CHECK(localNotice((id)empty,identity,TGReserve,2*NSEC_PER_SEC) == TGAbsent);
    CHECK(localNotice((id)empty,identity,TGReserve,2*NSEC_PER_SEC-1) == TGPreparing);
    CHECK(localNotice((id)empty,identity,TGComplete,2*NSEC_PER_SEC) == TGPreparing);
    CHECK(localNotice((id)empty,identity,TGRead,4*NSEC_PER_SEC-1) == TGHanded);
    CHECK(localNotice((id)empty,identity,TGRead,4*NSEC_PER_SEC) == TGAbsent);
#else
    NSMutableArray *empty = [NSMutableArray array];
    CHECK(!rememberPresentation(empty,identity,2.0));
    CHECK(rememberPresentation(empty,identity,3.999));
    CHECK(!rememberPresentation(empty,identity,4.0));
    CHECK(!rememberPresentation(empty,identity,1.0)); // Clock stepped back.
#endif
    QADuplicates *fresh = service();
    fresh.center.holdQuery = YES;
    CHECK(remote(fresh,@"independent-process",msg).sound);
    puts("independent_process_empty_center_delivers_first=1");
    QADuplicates *joined = service();
    [joined.center addNotificationRequest:(id)request(@"prior-process",((QANotice *)fresh.center.snapshot.firstObject).request.content,YES) withCompletionHandler:nil];
    CHECK(!remote(joined,@"already-visible",msg).sound);
    joined.center.holdQuery = YES;
    CHECK(!remote(joined,@"third-before-registration",msg).sound);
    QACenter *parallel = [QACenter new];
    __block unsigned active = 0;
    dispatch_apply(16, dispatch_get_global_queue(QOS_CLASS_DEFAULT,0), ^(size_t idx) {
#if TG_GROUP_NOTICES
        if (localNotice((id)parallel,identity,TGReserve,1) == TGAbsent) @synchronized (parallel) { active++; }
#else
        if (!recentlyPresented((id)parallel,identity)) @synchronized (parallel) { active++; }
#endif
    });
    CHECK(active == 1);
#if TG_GROUP_NOTICES
    for (int n=0; n<64; n++)
        CHECK(localNotice((id)parallel,@[@42,@7,@(n+1)],TGReserve,2) == TGAbsent);
    CHECK(localNotice((id)parallel,identity,TGRead,3) == TGAbsent);
#else
    for (int n=0; n<64; n++)
        CHECK(!recentlyPresented((id)parallel,@[@42,@7,@(n+1)]));
    CHECK(!recentlyPresented((id)parallel,identity));
#endif
    puts("concurrent_completions_16=1_active independent_accounts_and_messages=1 ttl_and_capacity=1");
#endif
#if QA_REVISED
    // Both queries take the same empty snapshot before either result is returned.
    QADuplicates *overlap = service(); overlap.center.pendingReads = [NSMutableArray array];
    dispatch_group_t deliveries = dispatch_group_create();
    __block unsigned overlapCallbacks = 0, activeSounds = 0;
    for (NSString *rid in @[@"parallel-A", @"parallel-B"]) {
        UNMutableNotificationContent *incoming = [UNMutableNotificationContent new];
        incoming.userInfo = msg; incoming.title = @"QA"; incoming.body = @"Synthetic";
        incoming.sound = UNNotificationSound.defaultSound;
        dispatch_group_enter(deliveries);
        [overlap didReceiveNotificationRequest:(id)request(rid,incoming,YES) withContentHandler:^(UNNotificationContent *value) {
            @synchronized (overlap) { overlapCallbacks++; if (value.sound) activeSounds++; }
            [overlap.center addNotificationRequest:(id)request(rid,value,YES) withCompletionHandler:nil];
            dispatch_group_leave(deliveries);
        }];
    }
    NSArray *reads = [overlap.center.pendingReads copy]; overlap.center.pendingReads = nil;
    CHECK(reads.count == 2);
    dispatch_apply(reads.count,dispatch_get_global_queue(QOS_CLASS_DEFAULT,0),^(size_t idx) {
        void (^reply)(NSArray *) = reads[idx]; reply(@[]);
    });
    CHECK(!dispatch_group_wait(deliveries,dispatch_time(DISPATCH_TIME_NOW,2*NSEC_PER_SEC)));
    CHECK(overlapCallbacks == 2 && activeSounds == (QA_RECENT ? 1 : 2));
    NSUInteger initialCards = overlap.center.snapshot.count;
#if TG_GROUP_NOTICES
    CHECK(initialCards == 1); // The second service looked again before its handler.
#else
    CHECK(initialCards == 2);
#endif
    reconcile(overlap); count(overlap,1,1);
    printf("empty_snapshots=2 handlers=%u active=%u initial_cards=%lu after_reconcile=1\n",overlapCallbacks,activeSounds,(unsigned long)initialCards);
#endif
    s=service();
    NSDictionary *direct=@{@"userId":@7, @"from_id":@42, @"msg_id":@11, @"aps":@{@"alert":@{@"loc-key":@"MESSAGE_TEXT",@"loc-args":@[@"QA"]}}};
    CHECK(remote(s,@"dm-first",direct).sound);
    CHECK((remote(s,@"dm-repeat",direct).sound == nil) == QA_REVISED);
    reconcile(s);count(s,1,2);
    s=service();
    remote(s,@"same-request",msg);remote(s,@"same-request",msg);reconcile(s);count(s,1,1);
#if QA_REVISED
    CHECK(![s.center.removed containsObject:@"same-request"]);
    // The first presented card must survive an expiration before the second
    // rich provider finishes, even though its exact identity is already visible.
    s=service(); first=remote(s,@"before-expiry",msg); deferDonation=YES;
    UNMutableNotificationContent *incoming=[UNMutableNotificationContent new];
    incoming.title=@"QA"; incoming.body=@"synthetic"; incoming.userInfo=msg; incoming.sound=UNNotificationSound.defaultSound;
    __block NSUInteger responses=0;
    [s didReceiveNotificationRequest:(id)request(@"expiring-repeat",incoming,YES) withContentHandler:^(UNNotificationContent *v) {
        responses++; CHECK(!v.userInfo[@"TeleGraphReplacedDelivered"]);
    }];
    [s serviceExtensionTimeWillExpire]; CHECK(responses==1 && s.center.cards[@"before-expiry"]);
    heldDonation(nil); heldDonation=nil; deferDonation=NO; CHECK(responses==1);
    // Two pending deliveries on the same extension instance each retain their own fallback.
    s=service(); deferDonation=YES; responses=0;
    for (int j=0;j<2;j++) {
        UNMutableNotificationContent *r=[incoming mutableCopy]; r.userInfo=sample(7,99,15+j,@"CHAT_MESSAGE_TEXT");
        [s didReceiveNotificationRequest:(id)request([NSString stringWithFormat:@"concurrent-%d",j],r,YES)
            withContentHandler:^(UNNotificationContent *v) { CHECK(![v.title isEqual:@"TeleGraph"]); responses++; }];
    }
    CHECK(responses==0); [s serviceExtensionTimeWillExpire]; CHECK(responses==2);
    heldDonation(nil); heldDonation=nil; deferDonation=NO; CHECK(responses==2);
    puts("two_pending_requests_both_delivered=2 expired_replacement_kept_original=1 shared_request_not_removed=1");
    // A real extension deadline preempts the separate asynchronous lookup. Late
    // donation, expiry and lookup may each fire, but only one handler may win.
    s=service(); s.center.holdQuery=YES;
    TGNoticeDelivery *pending=[TGNoticeDelivery new];
    UNMutableNotificationContent *fallback=[UNMutableNotificationContent new]; fallback.body=@"private";
    pending.generic=fallback;
    __block NSUInteger callbacks=0;
    pending.handler=^(UNNotificationContent *v){ callbacks++; CHECK([v.body isEqual:@"ready"]); };
    [pending checkIdentity:identity requestID:@"different" inCenter:(id)s.center];
    UNMutableNotificationContent *prepared=[UNMutableNotificationContent new]; prepared.body=@"ready";
    [pending finish:prepared]; CHECK(!callbacks);
    [pending expire]; [pending expire]; [pending finish:fallback]; CHECK(callbacks==1);
    // A silent or tardy notification-center callback still schedules the only local message.
    local(s, identity);
    NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:2];
    while (!s.center.snapshot.count && deadline.timeIntervalSinceNow > 0) [NSThread sleepForTimeInterval:.005];
    count(s,1,1);
    puts("expiry_late_callbacks=1 local_fallback=1");
#endif
#if QA_ACTIONS
    originalSystemCards(msg,identity);
    providerLocalCards();
    s = service();
    UNNotificationContent *actionable = remote(s, @"to-delete", msg);
    CHECK([[TGNotificationPresentation replyIdentityForRequest:(id)request(@"to-delete", actionable, YES)] isEqual:identity]);
    remote(s, @"other-account", sample(8,99,11,@"CHAT_MESSAGE_TEXT"));
    remote(s, @"other-chat", sample(7,98,11,@"CHAT_MESSAGE_TEXT"));
    remote(s, @"next", sample(7,99,12,@"CHAT_MESSAGE_TEXT"));
    UNNotificationContent *broadcast = remote(s, @"broadcast", sample(7,99,13,@"CHANNEL_MESSAGE_TEXT"));
    CHECK(![TGNotificationPresentation replyIdentityForRequest:(id)request(@"broadcast",broadcast,YES)]);
    NSDictionary *routeData = @{@"channel_id": @99, @"messages": @"11,14"};
    NSDictionary *control = @{@"data": @{@"loc_key": @"MESSAGE_DELETED", @"user_id": @7, @"custom": routeData}};
    NSArray *del = deletedPushRoute(control);
    CHECK([del[0] isEqual:@7] && [del[1] isEqual:identity[1]] && [del[2] containsObject:@11]);
    removeDeleted(del[0], del[1], del[2], (id)s.center, nil);
    CHECK(!s.center.cards[@"to-delete"] && s.center.cards[@"other-account"] && s.center.cards[@"other-chat"]
          && s.center.cards[@"next"] && s.center.cards[@"broadcast"]);
    CHECK(!deletedPushRoute(@{@"data":control[@"data"], @"user_id":@8}));
    CHECK(!deletedPushRoute(@{@"data":control[@"data"], @"p":@"opaque"}));
    CHECK(!deletedPushRoute(@{@"loc_key":@"READ_HISTORY", @"data":control[@"data"]}));
    CHECK(!deletedPushRoute(@{@"loc_key":@"MESSAGE_DELETED", @"user_id":@7, @"chat_id":@99, @"messages":@"11,abc"}));
    CHECK(!deletedPushRoute(@{@"loc_key":@"MESSAGE_DELETED", @"user_id":@7, @"messages":@"11"}));
    local(s, (@[@7,@42,@11]));
    removeDeleted(@7, @0, @[@11], (id)s.center, nil);
    CHECK(!s.center.cards[@"tgas-msg-7:42:11"] && s.center.cards[@"other-chat"]);
    puts("reply_identity=1 broadcast_readonly=1 delete_exact_only=1 malformed_preserved=5 nonchannel_scope=1");
#endif
    [NSFileManager.defaultManager removeItemAtURL:testRoot error:nil];
}
int main(void) { @autoreleasepool { run(); } return 0; }
