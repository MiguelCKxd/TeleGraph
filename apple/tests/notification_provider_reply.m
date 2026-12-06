// Validate system-rendered, localized and privacy-redacted Telegram alerts.
#define main avatar_suite_main
#import "notification_avatars.m"
#undef main

@interface ProviderRequest : NSObject
@property(strong) UNNotificationContent *content;
@property(readonly) id trigger;
@end
@implementation ProviderRequest
- (id)trigger { return self; }
- (BOOL)isKindOfClass:(Class)cls { return cls == UNPushNotificationTrigger.class || [super isKindOfClass:cls]; }
@end

static NSDictionary *push(NSString *category, id alert, NSDictionary *ids) {
    return @{@"aps": @{@"category":category, @"alert":alert}, @"user_id":@7, @"custom":ids};
}

static NSArray *route(NSDictionary *info, NSString *category) {
    UNMutableNotificationContent *c = [UNMutableNotificationContent new];
    c.userInfo = info; c.categoryIdentifier = category;
    ProviderRequest *r = [ProviderRequest new]; r.content = c;
    return [TGNotificationPresentation replyIdentityForRequest:(id)r];
}

int main(void) { @autoreleasepool {
    NSDictionary *person = @{@"from_id":@"42", @"msg_id":@"11"};
    NSDictionary *group = @{@"channel_id":@"83", @"msg_id":@17};
    NSDictionary *body = @{@"title":@"QA", @"body":@"QA"};
    NSArray *dm = @[@7,@42,@11], *room = @[@7,@(-1000000000083LL),@17];
    for (NSString *c in @[@"r",@"m",@"gr",@"gm"]) {
        BOOL g = [c hasPrefix:@"g"];
        NSDictionary *info = push(c,body,g ? group : person);
        CHECK([route(info,c) isEqual:g ? room : dm]);
        CHECK(!remoteMessageIdentity(info));
        CHECK([route(info,@"TeleGraphReply") isEqual:g ? room : dm]);
        CHECK(!route(info,@"")); CHECK(!route(info,@"TeleGraphReadOnly"));
        CHECK(!route(info,@"other"));
    }
    CHECK([route(push(@"r",@"QA",person),@"r") isEqual:dm]);
    CHECK([route(push(@"r",@{@"loc-key":@"MESSAGE_TEXT"},person),@"r") isEqual:dm]);
    NSDictionary *contentOnly = @{@"aps":@{@"alert":body},@"user_id":@7,@"custom":person};
    CHECK([route(contentOnly,@"r") isEqual:dm]); CHECK(!route(contentOnly,@"TeleGraphReply"));
    CHECK(!route(push(@"r",body,person),@"gr"));
    for (NSString *c in @[@"c",@"t",@"st",@"str",@"unknown"]) CHECK(!route(push(c,body,person),c));
    CHECK(!providerReplyIdentity(push(@"gr",body,person)));
    CHECK(!providerReplyIdentity(push(@"m",body,group)));
    CHECK(!providerReplyIdentity(push(@"r",@{},person)));
    CHECK(!providerReplyIdentity(push(@"r",body,@{@"from_id":@42,@"msg_id":@2147483648LL})));
    for (NSString *key in @[@"MESSAGE_NOTEXT",@"ENCRYPTED_MESSAGE",@"REACTION_TEXT",@"MESSAGE_PHOTOS",@"MESSAGE_DELETED",@"PINNED_TEXT"]) {
        CHECK(!providerReplyIdentity(push(@"r",@{@"loc-key":key,@"body":@"QA"},person)));
    }
    for (NSString *key in @[@"encryption_id",@"edit_date",@"messages",@"grouped_id",@"max_id",@"story_id",@"reaction",@"call_id"]) {
        NSMutableDictionary *ids=[person mutableCopy]; ids[key]=@1;
        CHECK(!providerReplyIdentity(push(@"r",body,ids)));
    }
    NSMutableDictionary *outer = [push(@"r",body,person) mutableCopy];
    outer[@"data"] = @{@"user_id":@8, @"custom":person};
    CHECK(!providerReplyIdentity(outer));
    outer[@"data"] = @{@"user_id":@7, @"custom":@{@"msg_id":@12,@"from_id":@42}};
    CHECK(!providerReplyIdentity(outer));
    CHECK([route(@{@"aps":@{@"category":@"r",@"alert":body},@"data":@{@"user_id":@7,@"custom":person}},@"r") isEqual:dm]);
    testRoot = [NSURL fileURLWithPath:[NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString]];
    CHECK([NSFileManager.defaultManager createDirectoryAtURL:testRoot withIntermediateDirectories:YES attributes:nil error:nil]);
    NSURL *policy = [testRoot URLByAppendingPathComponent:@"policy.plist"];
    CHECK([@{@"accounts":@[@7]} writeToURL:policy atomically:YES]);
    // A group with a rendered body exercises the extension without donating an intent.
    NSDictionary *rendered = push(@"gm",body,group);
    UNNotificationContent *visible = deliverPayload(rendered);
    CHECK([visible.categoryIdentifier isEqual:@"TeleGraphReply"]);
    CHECK(!visible.userInfo[@"TeleGraphIndividualMessage"]);
    CHECK([route(visible.userInfo,visible.categoryIdentifier) isEqual:room]);
    CHECK([@{@"accounts":@[]} writeToURL:policy atomically:YES]);
    UNNotificationContent *hidden = deliverPayload(rendered);
    CHECK(!hidden.categoryIdentifier.length && !route(hidden.userInfo,hidden.categoryIdentifier));
    CHECK([NSFileManager.defaultManager removeItemAtURL:testRoot error:nil]);
    puts("provider categories 4; localized and rendered alerts; account/dialog/message guards; redactions and other events retained");
}}
