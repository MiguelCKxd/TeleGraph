// Native host Catalyst or iOS test executable with synthetic fixtures and a stub Siri donation.
#import "../tools/ios/TeleGraphNotificationService.m"
#import <objc/runtime.h>
#import <IntentsUI/IntentsUI.h>

#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "FAIL line %d\n", __LINE__); exit(1); } } while (0)
static NSURL *testRoot;
static BOOL expireInRead;
static NSUInteger decorations;
static NSString *lastSender, *lastConversation;
static NSData *lastPhoto;
static IMP originalIntent;
static NSUInteger donations, updates;
static dispatch_semaphore_t providerAttempt;
static BOOL failDonation, failUpdate, deferDonation;
static void (^heldDonation)(NSError *);

@interface QAService : TeleGraphNotificationService @end
@implementation QAService
- (UNUserNotificationCenter *)noticeCenter { return nil; }
- (NSURL *)previewRoot {
    if (expireInRead) [self serviceExtensionTimeWillExpire];
    return testRoot;
}
@end

@interface QARecord : NSObject @end
@implementation QARecord
+ (INSendMessageIntent *)intentForContent:(UNNotificationContent *)content account:(NSString *)account
                                    peer:(NSString *)peer sender:(NSString *)sender photo:(NSData *)photo
                            conversation:(NSString *)conversation {
    decorations++; lastSender = sender; lastPhoto = photo; lastConversation = conversation;
    return ((INSendMessageIntent *(*)(id, SEL, id, id, id, id, id, id))originalIntent)(
        TGNotificationPresentation.class, _cmd, content, account, peer, sender, photo, conversation);
}

- (void)donateInteractionWithCompletion:(void (^)(NSError *))completion {
    donations++;
    CHECK([(INInteraction *)(id)self direction] == INInteractionDirectionIncoming);
    CHECK(completion != nil);
    if (deferDonation) heldDonation = [completion copy];
    else completion(failDonation ? [NSError errorWithDomain:@"QA" code:1 userInfo:nil] : nil);
}

- (UNNotificationContent *)contentByUpdatingWithProvider:(INSendMessageIntent *)intent error:(NSError **)error {
    updates++;
    CHECK(intent.sender.image && [intent imageForParameterNamed:@"sender"]);
    if (failUpdate) {
        if (providerAttempt) dispatch_semaphore_signal(providerAttempt);
        if (error) *error = [NSError errorWithDomain:@"QA" code:2 userInfo:nil];
        return nil;
    }
    return [(UNNotificationContent *)(id)self copy];
}
@end

static NSDictionary *envelope(NSDictionary *custom, NSString *key) {
    return @{@"user_id": @7, @"custom": custom,
             @"aps": @{@"alert": @{@"loc-key": key, @"loc-args": @[@"QA Sender", @"QA group"]}}};
}

static UNNotificationRequest *makeRequest(NSDictionary *payload) {
    UNMutableNotificationContent *original = [UNMutableNotificationContent new];
    original.title = @"QA Sender"; original.body = @"Synthetic message";
    original.userInfo = payload;
    return [UNNotificationRequest requestWithIdentifier:@"synthetic" content:original trigger:nil];
}

static UNNotificationContent *deliverPayload(NSDictionary *payload) {
    QAService *service = [QAService new];
    __block NSUInteger calls = 0;
    __block UNNotificationContent *received;
    [service didReceiveNotificationRequest:makeRequest(payload)
        withContentHandler:^(UNNotificationContent *content) { calls++; received = content; }];
    [service serviceExtensionTimeWillExpire];
    [service serviceExtensionTimeWillExpire];
    CHECK(calls == 1 && received != nil);
    return received;
}

static UNNotificationContent *deliver(NSDictionary *custom, NSString *key) {
    return deliverPayload(envelope(custom, key));
}

int main(int argc, const char *argv[]) { @autoreleasepool {
    SEL donate = @selector(donateInteractionWithCompletion:);
    method_setImplementation(class_getInstanceMethod(INInteraction.class, donate),
        method_getImplementation(class_getInstanceMethod(QARecord.class, donate)));
    NSData *placeholder = [TGNotificationPresentation avatarData:nil name:@"QA Sender" sender:@"42"];
    UIImage *image = [UIImage imageWithData:placeholder];
    CHECK(image.size.width == 128 && image.size.height == 128);
    CHECK([placeholder isEqual:[TGNotificationPresentation avatarData:[@"broken" dataUsingEncoding:NSUTF8StringEncoding] name:@"QA Sender" sender:@"42"]]);
    CHECK([placeholder isEqual:[TGNotificationPresentation avatarData:[NSMutableData dataWithLength:512*1024+1] name:@"QA Sender" sender:@"42"]]);
    for (NSString *name in @[@"Ána López", @"👩🏽‍💻 Kai", @"李 雷", @"", @"..."]) {
        CHECK([UIImage imageWithData:[TGNotificationPresentation avatarData:nil name:name sender:@"42"]].size.width == 128);
    }
    UIGraphicsImageRendererFormat *format = [UIGraphicsImageRendererFormat defaultFormat]; format.scale = 1;
    NSData *photo = [[[UIGraphicsImageRenderer alloc] initWithSize:CGSizeMake(384,384) format:format]
        PNGDataWithActions:^(UIGraphicsImageRendererContext *ctx) { [UIColor.redColor setFill]; [ctx fillRect:CGRectMake(0,0,384,384)]; }];
    NSData *smallPhoto = [TGNotificationPresentation avatarData:photo name:@"QA Sender" sender:@"42"];
    CHECK(![smallPhoto isEqual:placeholder] && [UIImage imageWithData:smallPhoto].size.width == 128);
    UNMutableNotificationContent *content = [UNMutableNotificationContent new];
    content.title = @"QA Sender"; content.body = @"Synthetic message";
    INPerson *legacy = [[INPerson alloc] initWithPersonHandle:[[INPersonHandle alloc] initWithValue:@"7:42" type:INPersonHandleTypeUnknown]
        nameComponents:nil displayName:content.title image:nil contactIdentifier:nil customIdentifier:@"7:42"];
    INSendMessageIntent *legacyIntent = [[INSendMessageIntent alloc] initWithRecipients:nil outgoingMessageType:INOutgoingMessageTypeOutgoingMessageText
        content:nil speakableGroupName:nil conversationIdentifier:@"7:42" serviceName:@"TeleGraph" sender:legacy attachments:nil];
    CHECK(legacyIntent.sender.image == nil && [legacyIntent imageForParameterNamed:@"sender"] == nil);
    if (argc > 1) {
        NSURL *output = [NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[1]] isDirectory:YES];
        [placeholder writeToURL:[output URLByAppendingPathComponent:@"initials-128.png"] atomically:YES];
        [smallPhoto writeToURL:[output URLByAppendingPathComponent:@"photo-synthetic-128.png"] atomically:YES];
        [[TGNotificationPresentation avatarData:[@"broken" dataUsingEncoding:NSUTF8StringEncoding] name:@"QA Sender" sender:@"42"]
            writeToURL:[output URLByAppendingPathComponent:@"corrupt-fallback-128.png"] atomically:YES];
    }
    for (id data in @[NSNull.null, photo]) {
        INSendMessageIntent *intent = [TGNotificationPresentation intentForContent:content account:@"7" peer:@"-99"
            sender:@"42" photo:data == NSNull.null ? nil : data conversation:@"QA group"];
        CHECK(intent.sender.image && [intent imageForParameterNamed:@"sender"]);
        CHECK([intent.sender.customIdentifier isEqual:@"7:42"] && [intent.conversationIdentifier isEqual:@"7:-99"]);
        CHECK([intent.sender.nameComponents.nickname isEqual:@"QA Sender"]);
        CHECK([intent.speakableGroupName.spokenPhrase isEqual:@"QA group"]);
        CHECK([intent.content isEqual:content.body]);
    }
    CHECK([TGNotificationPresentation decorateContent:content account:@"7" peer:@"42" sender:nil photo:photo conversation:nil] == content);

    SEL selector = @selector(intentForContent:account:peer:sender:photo:conversation:);
    originalIntent = method_setImplementation(class_getClassMethod(TGNotificationPresentation.class, selector),
        method_getImplementation(class_getClassMethod(QARecord.class, selector)));
    SEL update = @selector(contentByUpdatingWithProvider:error:);
    IMP originalUpdate = method_setImplementation(class_getInstanceMethod(UNNotificationContent.class, update),
        method_getImplementation(class_getInstanceMethod(QARecord.class, update)));
    testRoot = [[NSURL fileURLWithPath:NSTemporaryDirectory() isDirectory:YES] URLByAppendingPathComponent:NSUUID.UUID.UUIDString isDirectory:YES];
    [NSFileManager.defaultManager createDirectoryAtURL:[testRoot URLByAppendingPathComponent:@"7"] withIntermediateDirectories:YES attributes:nil error:nil];
    NSURL *policy = [testRoot URLByAppendingPathComponent:@"policy.plist"];
    [@{@"accounts": @[@7], @"generic": @"Private message"} writeToURL:policy atomically:YES];
    NSURL *cached = [testRoot URLByAppendingPathComponent:@"7/42.jpg"];
    NSDictionary *direct = @{@"msg_id": @11, @"from_id": @42};
    UNNotificationContent *notice = deliver(direct, @"MESSAGE_TEXT");
    CHECK(decorations == 1 && lastPhoto == nil && [lastSender isEqual:@"42"]);
    CHECK([notice.body isEqual:content.body]);
    [photo writeToURL:cached atomically:YES];
    deliver(direct, @"MESSAGE_TEXT"); CHECK([lastPhoto isEqual:photo]);
    NSDictionary *nested = @{@"data": @{@"custom": direct, @"user_id": @7, @"loc_key": @"MESSAGE_TEXT",
                                          @"loc_args": @[@"Wrong if outer APS wins"]},
                             @"aps": envelope(direct, @"MESSAGE_TEXT")[@"aps"]};
    notice = deliverPayload(nested);
    CHECK([lastPhoto isEqual:photo] && [notice.title isEqual:@"QA Sender"] && [notice.threadIdentifier isEqual:@"7:42"]);
    NSDictionary *flat = @{@"userId": @7, @"msg_id": @"11", @"from_id": @"42", @"aps": nested[@"aps"]};
    NSUInteger flatStart = updates;
    notice = deliverPayload(flat);
    CHECK(updates == flatStart + 1 && [lastPhoto isEqual:photo] && [notice.threadIdentifier isEqual:@"7:42"]);
    notice = deliverPayload(@{@"user_id": @"7", @"channel_id": @99, @"chat_from_id": @42, @"msg_id": @11,
                              @"loc-key": @"CHAT_MESSAGE_TEXT", @"loc-args": @[@"QA author", @"QA group", @"QA text"]});
    CHECK(updates == flatStart + 2 && [lastSender isEqual:@"42"] && [lastPhoto isEqual:photo] &&
          [notice.title isEqual:@"QA author"] && [lastConversation isEqual:@"QA group"] && [notice.threadIdentifier isEqual:@"7:-1000000000099"]);
    notice = deliver(@{@"msg_id": @11, @"channel_id": @99}, @"CHANNEL_MESSAGE_TEXT");
    CHECK(updates == flatStart + 3 && [lastSender isEqual:@"-1000000000099"]);
    for (NSDictionary *ambiguous in @[
        envelope(@{@"msg_id": @11, @"channel_id": @99}, @"CHAT_MESSAGE_TEXT"),
        envelope(@{@"msg_id": @11, @"chat_id": @99, @"from_id": @42}, @"CHAT_MESSAGE_CONTACT"),
        envelope(@{@"msg_id": @11, @"chat_id": @99, @"chat_from_id": @42}, @"CHAT_MESSAGE_STORY")
    ]) { deliverPayload(ambiguous); CHECK(updates == flatStart + 3); }
    NSUInteger allowed = donations;
    for (NSDictionary *rejected in @[
        @{@"user_id": @7, @"custom": direct, @"loc_key": @"CHANNEL_MESSAGE_TEXT", @"aps": nested[@"aps"]},
        @{@"userId": @7, @"user_id": @8, @"msg_id": @11, @"from_id": @42, @"aps": nested[@"aps"]},
        @{@"userId": @7, @"msg_id": @11, @"from_id": @42, @"custom": @{@"msg_id": @11, @"from_id": @66}},
        @{@"msg_id": @11, @"from_id": @42, @"aps": nested[@"aps"]},
        @{@"accountId": @7, @"msg_id": @11, @"from_id": @42, @"aps": nested[@"aps"]},
        @{@"userId": @7, @"p": @"synthetic", @"msg_id": @11, @"from_id": @42, @"aps": nested[@"aps"]},
        @{@"user_id": @7, @"custom": direct, @"loc-key": @"ENCRYPTED_MESSAGE", @"aps": nested[@"aps"]},
        @{@"user_id": @7, @"custom": @{@"msg_id": @11, @"from_id": @42, @"encryption_id": @44}, @"aps": nested[@"aps"]},
        @{@"data": nested[@"data"], @"user_id": @8, @"aps": nested[@"aps"]},
        @{@"data": nested[@"data"], @"custom": @{@"msg_id": @11, @"from_id": @66}, @"aps": nested[@"aps"]},
        @{@"data": @{@"custom": direct}, @"user_id": @7, @"aps": nested[@"aps"]},
        @{@"data": @{@"user_id": @7, @"custom": direct, @"loc_key": @"MESSAGE_NOTEXT"}, @"aps": nested[@"aps"]},
        @{@"data": @{@"user_id": @YES, @"custom": direct}, @"aps": nested[@"aps"]},
        @{@"data": @{@"user_id": @7, @"custom": @"malformed"}, @"aps": nested[@"aps"]},
        @{@"user_id": @7, @"custom": direct, @"data": @{@"loc_key": @"MESSAGE_HIDDEN"}, @"aps": nested[@"aps"]},
    ]) {
        notice = deliverPayload(rejected);
        CHECK([notice.title isEqual:@"TeleGraph"] && donations == allowed);
    }
    notice = deliverPayload(@{@"data": nested[@"data"], @"aps": envelope(direct, @"ENCRYPTED_MESSAGE")[@"aps"]});
    CHECK([notice.body isEqual:content.body] && donations == allowed);
    NSUInteger beforeUpdates = updates;
    failDonation = YES;
    notice = deliverPayload(nested);
    CHECK(updates == beforeUpdates + 1 && [notice.body isEqual:content.body]);
    beforeUpdates = updates;
    failDonation = NO; failUpdate = YES;
    notice = deliverPayload(nested);
    CHECK(updates == beforeUpdates + 1 && [notice.body isEqual:content.body]);
    failUpdate = NO;
    [NSFileManager.defaultManager setAttributes:@{NSFileModificationDate: [NSDate dateWithTimeIntervalSinceNow:-4*86400]} ofItemAtPath:cached.path error:nil];
    deliver(direct, @"MESSAGE_TEXT"); CHECK(lastPhoto == nil);
    [@"broken" writeToURL:cached atomically:YES encoding:NSUTF8StringEncoding error:nil];
    notice = deliver(direct, @"MESSAGE_TEXT"); CHECK([notice.body isEqual:content.body]);
    for (NSString *senderField in @[@"chat_from_broadcast_id", @"chat_from_group_id"]) {
        notice = deliver(@{@"msg_id": @11, @"chat_id": @99, @"chat_from_id": @42, senderField: @81}, @"CHAT_MESSAGE_TEXT");
        CHECK([lastSender isEqual:@"-1000000000081"] && [notice.threadIdentifier isEqual:@"7:-99"]);
    }
    NSUInteger before = decorations;
    for (NSString *key in @[@"MESSAGE_NOTEXT", @"CHAT_MESSAGE_NO_TEXT", @"ENCRYPTED_MESSAGE", @"CHAT_MESSAGE_HIDDEN"]) deliver(direct, key);
    CHECK(decorations == before);
    deliver(@{@"msg_id": @11, @"from_id": @"../42"}, @"MESSAGE_TEXT"); CHECK(decorations == before);
    [@{@"accounts": @[], @"generic": @"Private message"} writeToURL:policy atomically:YES];
    notice = deliver(direct, @"MESSAGE_TEXT");
    CHECK(decorations == before && [notice.title isEqual:@"TeleGraph"] && [notice.body isEqual:@"Private message"]);
    [@{@"accounts": @[@7]} writeToURL:policy atomically:YES];
    QAService *delayedService = [QAService new];
    deferDonation = YES;
    __block NSUInteger deliveries = 0;
    __block UNNotificationContent *delayedContent;
    void (^record)(UNNotificationContent *) = ^(UNNotificationContent *value) { deliveries++; delayedContent = value; };
    [delayedService didReceiveNotificationRequest:makeRequest(nested) withContentHandler:record];
    CHECK(heldDonation && deliveries == 0);
    [@{@"accounts": @[]} writeToURL:policy atomically:YES];
    heldDonation(nil); heldDonation = nil;
    CHECK(deliveries == 1 && [delayedContent.title isEqual:@"TeleGraph"]);
    [@{@"accounts": @[@7]} writeToURL:policy atomically:YES];
    dispatch_semaphore_t received = dispatch_semaphore_create(0);
    [delayedService didReceiveNotificationRequest:makeRequest(nested) withContentHandler:^(UNNotificationContent *value) {
        record(value); dispatch_semaphore_signal(received);
    }];
    CHECK(dispatch_semaphore_wait(received, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC)) == 0);
    CHECK(deliveries == 2 && [delayedContent.body isEqual:content.body]);
    beforeUpdates = updates;
    heldDonation(nil); heldDonation = nil;
    [delayedService serviceExtensionTimeWillExpire];
    CHECK(deliveries == 2 && updates == beforeUpdates);
    // A provider that needs a successful donation must get a second opportunity
    // when Siri completes after the first second. Synchronize on the early call.
    failUpdate = YES;
    providerAttempt = dispatch_semaphore_create(0);
    [delayedService didReceiveNotificationRequest:makeRequest(nested) withContentHandler:record];
    CHECK(dispatch_semaphore_wait(providerAttempt, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC)) == 0);
    CHECK(deliveries == 2);
    providerAttempt = nil;
    failUpdate = NO;
    beforeUpdates = updates;
    heldDonation(nil); heldDonation = nil;
    CHECK(deliveries == 3 && updates == beforeUpdates + 1 && [delayedContent.body isEqual:content.body]);
    // Expiration delivers the permitted fallback once, even if a callback comes later.
    [delayedService didReceiveNotificationRequest:makeRequest(nested) withContentHandler:record];
    [delayedService serviceExtensionTimeWillExpire]; [delayedService serviceExtensionTimeWillExpire];
    beforeUpdates = updates;
    heldDonation(nil); heldDonation = nil;
    CHECK(deliveries == 4 && updates == beforeUpdates && [delayedContent.body isEqual:content.body]);
    // Changes to preview permissions also apply on the deadline path.
    [delayedService didReceiveNotificationRequest:makeRequest(nested) withContentHandler:record];
    [@{@"accounts": @[]} writeToURL:policy atomically:YES];
    [delayedService serviceExtensionTimeWillExpire]; heldDonation(nil); heldDonation = nil;
    CHECK(deliveries == 5 && [delayedContent.title isEqual:@"TeleGraph"]);
    [@{@"accounts": @[@7]} writeToURL:policy atomically:YES];
    deferDonation = NO;
    expireInRead = YES;
    notice = deliver(direct, @"MESSAGE_TEXT");
    CHECK([notice.title isEqual:@"TeleGraph"] && [notice.body isEqual:@"New message"]);
    // Exercise Apple's real provider separately. Host entitlements and the
    // notification UI are outside this harness. Siri donation stays stubbed.
    method_setImplementation(class_getInstanceMethod(UNNotificationContent.class, update), originalUpdate);
    INSendMessageIntent *probe = [TGNotificationPresentation intentForContent:content account:@"7" peer:@"42"
        sender:@"42" photo:photo conversation:nil];
    __block UIImage *transferred = nil;
    __block BOOL imageReady = NO;
    [[probe imageForParameterNamed:@"sender"] fetchUIImageWithCompletion:^(UIImage *image) {
        @synchronized (probe) { transferred = image; imageReady = YES; }
    }];
    NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:3];
    while (deadline.timeIntervalSinceNow > 0) {
        @synchronized (probe) { if (imageReady) break; }
        [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.01]];
    }
    CHECK(imageReady && [UIImagePNGRepresentation(transferred) isEqual:smallPhoto]);
    NSError *providerError = nil;
    UNNotificationContent *probeContent = [content contentByUpdatingWithProvider:probe error:&providerError];
    printf("Host system provider returned content=%d error=%d\n", probeContent != nil, providerError != nil);
    [NSFileManager.defaultManager removeItemAtURL:testRoot error:nil];
    puts("OK native avatars: real/missing/corrupt/oversized/Unicode; intent sender image; account/group policy; bounded expiry and exactly-once fallback");
    return 0;
} }
