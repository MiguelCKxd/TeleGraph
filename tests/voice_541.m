#define main avatar_suite
#import "notification_avatars.m"
#undef main
#import "../tools/ios/TeleGraphSiri.m"

static int failed;
#define VERIFY(condition, name) do { BOOL ok = !!(condition); printf("%s %s\n",ok ? "OK" : "FAIL",name); if(!ok) failed++; } while(0)

static NSArray *cards;
static BOOL hold, allowCar = YES;
static IMP originalInfo;
static NSDictionary *carInfo(NSBundle *bundle, SEL selector) {
    NSDictionary *base = ((id(*)(id,SEL))originalInfo)(bundle,selector);
    if (bundle != NSBundle.mainBundle) return base;
    NSMutableDictionary *result = [base mutableCopy] ?: [NSMutableDictionary dictionary];
    result[@"TeleGraphCarPlayEnabled"] = @(allowCar);
    return result;
}
@interface FakePush : NSObject
@property(copy) NSString *identifier;
@property(strong) UNNotificationContent *content;
@end
@implementation FakePush
- (id)trigger { return self; }
- (BOOL)isKindOfClass:(Class)cls { return cls == UNPushNotificationTrigger.class || [super isKindOfClass:cls]; }
@end
@interface Exclusion : NSObject @end
@implementation Exclusion
- (INConditionalOperator)identifiersOperator { return INConditionalOperatorNone; }
@end
static void (^delayed)(NSArray *);
static NSUInteger additions;
static BOOL measure;
static CGFloat width;
static IMP originalDraw;
static void captureDraw(NSString *letters, SEL selector, CGPoint point, NSDictionary *attributes) {
    if (measure) {
        CGRect bounds = {point, [letters sizeWithAttributes:attributes]};
        CGRect placed = CGContextConvertRectToDeviceSpace(UIGraphicsGetCurrentContext(), bounds);
        width = placed.size.width;
        CHECK(fabs(CGRectGetMidX(placed) - 64) < .01 && fabs(CGRectGetMidY(placed) - 64) < .01);
    }
    ((void(*)(id,SEL,CGPoint,id))originalDraw)(letters,selector,point,attributes);
}
@interface VoiceCenter : NSObject
@end
@implementation VoiceCenter
+ (id)currentNotificationCenter { return [VoiceCenter new]; }
- (void)getDeliveredNotificationsWithCompletionHandler:(void (^)(NSArray *))completion {
    if (hold) delayed = [completion copy];
    else completion(cards);
}
- (void)addNotificationRequest:(UNNotificationRequest *)request withCompletionHandler:(void (^)(NSError *))done {
    ++additions;
    done(nil);
}
- (BOOL)canAccessProtectedData { return YES; }
@end

@interface Card : NSObject
@property(strong) UNNotificationRequest *request;
@end
@implementation Card @end

static UNNotificationRequest *local(NSString *category, NSArray *route) {
    UNMutableNotificationContent *content = [UNMutableNotificationContent new];
    content.title = @"QA"; content.body = @"sample"; content.categoryIdentifier = category;
    content.userInfo = @{@"TeleGraphLocalMessage":@[@7,@42,@11], @"TeleGraphMessageRoute":route};
    return [UNNotificationRequest requestWithIdentifier:@"tgas-msg-7:42:11" content:content trigger:nil];
}
static INSearchForMessagesIntent *search(NSString *key) {
    return [[INSearchForMessagesIntent alloc] initWithRecipients:nil senders:nil searchTerms:nil
        attributes:INMessageAttributeOptionUnread dateTimeRange:nil identifiers:nil
        notificationIdentifiers:@[key] speakableGroupNames:nil conversationIdentifiers:nil];
}
static void swap(Class target, Class source, SEL selector) {
    method_setImplementation(class_getInstanceMethod(target,selector),method_getImplementation(class_getInstanceMethod(source,selector)));
}

int main(void) { @autoreleasepool {
    SEL draw = @selector(drawAtPoint:withAttributes:);
    originalDraw = method_setImplementation(class_getInstanceMethod(NSString.class,draw),(IMP)captureDraw);
    for (NSString *name in @[@"QA User", @"ﬄ ﬄ", @"ﬗ ﬗ", @"⚡‍🔥 ⚡‍🔥", @"👩🏽‍💻 李"]) {
        width = 0;
        measure = YES;
        NSData *bytes = [TGNotificationPresentation avatarData:nil name:name sender:@"42"];
        measure = NO;
        printf("width=%.2f ",width);
        VERIFY(bytes.length && width > 0 && width <= 112.01, "initials inside 128 px");
    }
    method_setImplementation(class_getInstanceMethod(NSString.class,draw),originalDraw);
    swap(INInteraction.class,QARecord.class,@selector(donateInteractionWithCompletion:));
    swap(UNNotificationContent.class,QARecord.class,@selector(contentByUpdatingWithProvider:error:));
    swap(TGVoiceRequest.class,VoiceCenter.class,@selector(canAccessProtectedData));
    swap(object_getClass(UNUserNotificationCenter.class),object_getClass(VoiceCenter.class),@selector(currentNotificationCenter));
    Method info = class_getInstanceMethod(NSBundle.class,@selector(infoDictionary));
    originalInfo = method_setImplementation(info,(IMP)carInfo);
    TGVoiceHandler *handler = [TGVoiceHandler new];
    __block NSDictionary *payload;
    TGVoiceDispatch = ^(TGVoiceRequest *r) {
        payload = [NSJSONSerialization JSONObjectWithData:[r.payloadJSON dataUsingEncoding:NSUTF8StringEncoding] options:0 error:NULL];
        [r finishJSON:@"[]"];
    };
    NSArray *triplet = @[@7,@42,@11];
    Card *card = [Card new]; cards = @[card];
    for (NSString *category in @[@"TeleGraphMessage", @"TeleGraphReadOnly", @"TeleGraphReply"]) {
        card.request = local(category,triplet);
        payload = nil;
        [handler handleSearchForMessages:search(card.request.identifier) completion:^(id r){}];
        VERIFY(([payload[@"notificationRoutes"] isEqual:@[triplet]] == ![category isEqual:@"TeleGraphReply"]), category.UTF8String);
        if ([category isEqual:@"TeleGraphReadOnly"])
            VERIFY(![TGNotificationPresentation replyIdentityForRequest:card.request],"read-only has no reply");
    }
    card.request = local(@"TeleGraphMessage",@[@7,@42,@12]);
    payload = nil;
    [handler handleSearchForMessages:search(card.request.identifier) completion:^(id r){}];
    VERIFY(!payload,"route must match delivered identity");
    card.request = local(@"TeleGraphMessage",triplet);
    VoiceCenter *center = [VoiceCenter new];
    [TGNotificationPresentation postLocal:card.request center:(id)center completion:^(NSError *error){}];
    VERIFY(!additions,"visible local replay does not resubmit");
    additions = 0;
    [TGNotificationPresentation postLocal:local(@"TeleGraphReadOnly",triplet) center:(id)center completion:^(NSError *error){}];
    VERIFY(additions == 1,"category change replaces local");
    INPerson *recipient = TGVoicePerson(@"[\"a\",18]",@"QA");
    INSendMessageIntent *intent = [[INSendMessageIntent alloc] initWithRecipients:@[recipient]
        outgoingMessageType:INOutgoingMessageTypeOutgoingMessageText content:@"sample" speakableGroupName:nil
        conversationIdentifier:@"[\"a\",17]" serviceName:@"TeleGraph" sender:nil attachments:nil];
    payload = nil;
    [handler handleSendMessage:intent completion:^(id r){}];
    VERIFY(!payload || [payload[@"recipient"] isEqual:recipient.customIdentifier],"recipient survives bridge for validation");

    testRoot = [NSURL fileURLWithPath:[NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString]];
    CHECK([NSFileManager.defaultManager createDirectoryAtURL:testRoot withIntermediateDirectories:YES attributes:nil error:nil]);
    NSURL *policy = [testRoot URLByAppendingPathComponent:@"policy.plist"];
    CHECK([@{@"accounts":@[@7]} writeToURL:policy atomically:YES]);
    NSDictionary *direct = envelope(@{@"msg_id":@11,@"from_id":@42},@"MESSAGE_TEXT");
    NSDictionary *hidden = envelope(@{@"msg_id":@11,@"from_id":@42,@"loc_key":@"MESSAGE_HIDDEN"},@"MESSAGE_TEXT");
    NSDictionary *channel = envelope(@{@"msg_id":@11,@"channel_id":@99},@"CHANNEL_MESSAGE_TEXT");
    FakePush *push = [FakePush new]; push.identifier = @"push-card";
    push.content = deliverPayload(channel);
    card.request = (id)push;
    payload = nil;
    [handler handleSearchForMessages:search(push.identifier) completion:^(id r){}];
    NSArray *expected = @[@[@7,@(-1000000000099LL),@11]];
    VERIFY([push.content.categoryIdentifier isEqual:@"TeleGraphReadOnly"] &&
           ![TGNotificationPresentation replyIdentityForRequest:card.request] &&
           [payload[@"notificationRoutes"] isEqual:expected],"extension to voice, channel is read-only");
    push.content = deliverPayload(direct);
    payload = nil;
    [handler handleSearchForMessages:search(push.identifier) completion:^(id r){}];
    VERIFY([payload[@"notificationRoutes"] isEqual:@[triplet]],"extension to voice, direct message");
    allowCar = NO; payload = nil;
    [handler handleSearchForMessages:search(push.identifier) completion:^(id r){}];
    VERIFY(!payload,"disabled CarPlay refuses stale card");
    allowCar = YES;
    payload = nil;
    INSearchForMessagesIntent *excluded = [[INSearchForMessagesIntent alloc] initWithRecipients:nil senders:nil searchTerms:nil
        attributes:INMessageAttributeOptionUnread dateTimeRange:nil identifiers:@[@"id"]
        notificationIdentifiers:nil speakableGroupNames:nil conversationIdentifiers:nil];
    SEL op = @selector(identifiersOperator);
    Method method = class_getInstanceMethod(excluded.class, op);
    IMP originalOperator = method_setImplementation(method,method_getImplementation(class_getInstanceMethod(Exclusion.class,op)));
    CHECK(excluded.identifiersOperator == INConditionalOperatorNone && excluded.identifiers.count == 1);
    [handler handleSearchForMessages:excluded completion:^(id r){}];
    method_setImplementation(method,originalOperator);
    VERIFY(!payload,"negative identifier is not an inclusion");
    card.request = local(@"TeleGraphMessage",triplet);
    NSUInteger before = donations;
    UNNotificationContent *private = deliverPayload(hidden);
    VERIFY([private.title isEqual:@"TeleGraph"] && before == donations && !private.categoryIdentifier.length,"inner privacy flag");
    hold = YES;
    __block NSUInteger callbacks = 0;
    dispatch_semaphore_t response = dispatch_semaphore_create(0);
    [handler handleSearchForMessages:search(card.request.identifier) completion:^(id r){ callbacks++; dispatch_semaphore_signal(response); }];
    payload = nil;
    QAService *ext = [QAService new]; failUpdate = YES; deferDonation = YES;
    __block NSUInteger deliveries = 0;
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    uint64_t start = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
    [ext didReceiveNotificationRequest:makeRequest(direct) withContentHandler:^(UNNotificationContent *value) {
        deliveries++; dispatch_semaphore_signal(done);
    }];
    long timedOut = dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 2800*NSEC_PER_MSEC));
    printf("elapsed_ms=%llu\n",(clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)-start)/NSEC_PER_MSEC);
    VERIFY(timedOut == 0,"provider failure plus missing donation callback bounded");
    [ext serviceExtensionTimeWillExpire];
    if (heldDonation) heldDonation(nil);
    VERIFY(deliveries == 1,"expiry and late donation exactly once");
    VERIFY(dispatch_semaphore_wait(response,dispatch_time(DISPATCH_TIME_NOW,500*NSEC_PER_MSEC)) == 0 &&
           callbacks == 1,"bounded delivered notice lookup");
    if (delayed) delayed(cards);
    VERIFY(!payload && callbacks == 1,"stale notification lookup ignored");
    [NSFileManager.defaultManager removeItemAtURL:testRoot error:nil];
    method_setImplementation(info,originalInfo);
    return failed ? 1 : 0;
}}
