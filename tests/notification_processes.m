// A separate executable per service. Only the notification-center snapshot and
// system content handler are simulated, using files in the disposable QA group.
#import "../tools/ios/TeleGraphNotificationService.m"
#import <TargetConditionals.h>
#import <sys/mman.h>

@interface TestPush : NSObject @end
@implementation TestPush
- (BOOL)isKindOfClass:(Class)c { return c == UNPushNotificationTrigger.class || [super isKindOfClass:c]; }
@end
@interface TestRequest : NSObject
@property(copy) NSString *identifier;
@property(strong) id trigger;
@property(strong) UNNotificationContent *content;
@end
@implementation TestRequest @end
@interface TestNotice : NSObject
@property(strong) TestRequest *request;
@end
@implementation TestNotice @end
@interface TestCenter : NSObject
@property(strong) NSURL *fixture;
@property NSUInteger reads, removed;
@property BOOL stale;
@end
@implementation TestCenter
- (void)getDeliveredNotificationsWithCompletionHandler:(void (^)(NSArray *))completion {
    NSMutableArray *result = [NSMutableArray array];
    if (++self.reads > 1 && !self.stale) {
        for (NSURL *file in [NSFileManager.defaultManager contentsOfDirectoryAtURL:self.fixture includingPropertiesForKeys:nil options:0 error:nil]) {
            if (![file.pathExtension isEqual:@"card"]) continue;
            UNMutableNotificationContent *content = [UNMutableNotificationContent new];
            content.userInfo = [NSDictionary dictionaryWithContentsOfURL:file];
            TestRequest *request = [TestRequest new]; request.identifier = file.lastPathComponent.stringByDeletingPathExtension;
            request.content = content; request.trigger = [TestPush new];
            TestNotice *notice = [TestNotice new]; notice.request = request; [result addObject:notice];
        }
    }
    completion(result);
}
- (void)removeDeliveredNotificationsWithIdentifiers:(NSArray *)ids {
    for (NSString *rid in ids) {
        NSURL *file = [self.fixture URLByAppendingPathComponent:[rid stringByAppendingPathExtension:@"card"]];
        if ([NSFileManager.defaultManager removeItemAtURL:file error:nil]) self.removed++;
    }
}
@end

static NSDictionary *runFixture(NSURL *root, NSString *group, NSString *mode, NSString *rid,
                                long long account, long long peer, long long msg, BOOL waitForInput) {
    NSURL *fixture = [root URLByAppendingPathComponent:@"test-cards" isDirectory:YES];
    [NSFileManager.defaultManager createDirectoryAtURL:fixture withIntermediateDirectories:YES attributes:nil error:nil];
    TestCenter *center = [TestCenter new]; center.fixture = fixture; center.stale = [mode isEqual:@"stale"];
    TGNoticeDelivery *delivery = [TGNoticeDelivery new];
#if TG_GROUP_NOTICES
    delivery.memoryRoot = root; delivery.memoryGroup = [mode isEqual:@"no-ipc"] ? nil : group;
#endif
    NSArray *identity = @[@(account),@(peer),@(msg)];
    UNMutableNotificationContent *content = [UNMutableNotificationContent new];
    content.userInfo = @{@"TeleGraphIndividualMessage":@YES, @"TeleGraphHasSenderPhoto":@YES,
                         @"user_id":@(account),@"from_id":@(peer),@"msg_id":@(msg),
                         @"aps":@{@"alert":@{@"loc-key":@"MESSAGE_TEXT"}}};
    content.sound = UNNotificationSound.defaultSound;
    delivery.generic = content;
    delivery.policyAllowsPreview = ^{ return YES; };
    __block NSDictionary *result;
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    uint64_t start = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
    delivery.handler = ^(UNNotificationContent *output) {
        if ([mode isEqual:@"crash-before-handoff"]) _exit(63);
        [output.userInfo writeToURL:[fixture URLByAppendingPathComponent:[rid stringByAppendingPathExtension:@"card"]] atomically:YES];
        if ([mode isEqual:@"crash-after-handoff"]) _exit(64);
        result = @{@"active":@(output.sound != nil),@"reads":@(center.reads),@"removed":@(center.removed),
                   @"replaced":@([output.userInfo[@"TeleGraphReplacedDelivered"] isEqual:@YES]),
                   @"photo":@([output.userInfo[@"TeleGraphHasSenderPhoto"] isEqual:@YES]),
                   @"elapsed_us":@((clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW) - start) / 1000)};
        dispatch_semaphore_signal(done);
    };
    [delivery checkIdentity:identity requestID:rid inCenter:(id)center];
    if (waitForInput) { puts("READY"); fflush(stdout); if (getchar() == EOF) abort(); }
    [delivery finish:content];
    if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 3*NSEC_PER_SEC))) abort();
    // In the asynchronous case the caller may have woken just before the
    // service returned from the handler. Leave the caller explicitly in charge
    // of whether this process lives past handoff; the crash modes exercise both.
    return result;
}

#if TARGET_OS_SIMULATOR
@interface MemoryScene : UIResponder <UIWindowSceneDelegate>
@property(nonatomic, strong) UIWindow *window;
@end
@implementation MemoryScene
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options {
    self.window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
    self.window.rootViewController = [UIViewController new]; [self.window makeKeyAndVisible];
}
@end
@interface MemoryApp : UIResponder <UIApplicationDelegate> @end
@implementation MemoryApp
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    NSDictionary *env = NSProcessInfo.processInfo.environment;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_DEFAULT,0), ^{
        NSString *group = @"group.org.tgas.qa.dual";
        NSURL *groupDir = [NSFileManager.defaultManager containerURLForSecurityApplicationGroupIdentifier:group];
        NSString *op = env[@"TG_QA_ROLE"];
        NSDictionary *res = @{@"group":@NO};
        if (groupDir) {
            if ([op isEqual:@"clear"]) {
                shm_unlink([group stringByAppendingString:@"/nd1"].UTF8String);
                [NSFileManager.defaultManager removeItemAtURL:[groupDir URLByAppendingPathComponent:@"test-cards"] error:nil];
                res = @{@"cleared":@YES};
            } else {
                res = runFixture(groupDir, group, @"normal", op, 7, 42, [env[@"TG_QA_MSG"] longLongValue], NO);
            }
        }
        NSURL *own = [NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
        [NSFileManager.defaultManager createDirectoryAtURL:own withIntermediateDirectories:YES attributes:nil error:nil];
        [[NSJSONSerialization dataWithJSONObject:res options:0 error:nil] writeToURL:[own URLByAppendingPathComponent:@"result.json"] atomically:YES];
    });
    return YES;
}
@end
int main(int argc, char **argv) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(MemoryApp.class)); }
}
#else
int main(int argc, char **argv) {
    @autoreleasepool {
        if (argc != 8) return 2;
        NSURL *root = [NSURL fileURLWithPath:@(argv[1]) isDirectory:YES];
        NSString *group = @(argv[2]); NSString *mode = @(argv[3]);
        if ([mode isEqual:@"cleanup"]) { shm_unlink([group stringByAppendingString:@"/nd1"].UTF8String); return 0; }
        if ([mode isEqual:@"latency"]) {
            NSMutableArray *times = [NSMutableArray array];
            TestCenter *center = [TestCenter new];
            UNMutableNotificationContent *content = [UNMutableNotificationContent new];
            content.userInfo = @{@"TeleGraphIndividualMessage": @YES};
            for (int i=0; i<420; ++i) @autoreleasepool {
                TGNoticeDelivery *delivery = [TGNoticeDelivery new];
                BOOL useGroup = [@(argv[4]) isEqual:@"group"];
#if TG_GROUP_NOTICES
                if (useGroup) { delivery.memoryRoot = root; delivery.memoryGroup = group; }
#endif
                __block unsigned callbacks = 0;
                delivery.handler = ^(UNNotificationContent *v) { callbacks++; };
                center.reads = 0;
                uint64_t before = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
                [delivery checkIdentity:@[@7,@42,@(i+1)] requestID:@"synthetic" inCenter:(id)center];
                [delivery finish:content];
                double elapsed = (clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)-before)/1000.;
                if (callbacks != 1 || center.reads != 1) abort();
                if (i>=20) [times addObject:@(elapsed)];
            }
            puts([[NSString alloc] initWithData:[NSJSONSerialization dataWithJSONObject:times options:0 error:nil]
                                         encoding:NSUTF8StringEncoding].UTF8String); return 0;
        }
#if TG_GROUP_NOTICES
        if ([mode isEqual:@"measure"]) {
            NSMutableArray *times = [NSMutableArray array];
            for (int i=0;i<1000;i++) {
                NSArray *identity = @[@7,@42,@(i)];
                uint64_t before = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
                TGStage earlier = sharedNotice(group,root,identity,before);
                if (earlier != TGAbsent) abort();
                [times addObject:@((clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)-before)/1000.)];
            }
            puts([[NSString alloc] initWithData:[NSJSONSerialization dataWithJSONObject:times options:0 error:nil]
                                         encoding:NSUTF8StringEncoding].UTF8String); return 0;
        }
#endif
        NSDictionary *res = runFixture(root,group,mode,@(argv[4]),atoll(argv[5]),atoll(argv[6]),atoll(argv[7]),YES);
        puts([[NSString alloc] initWithData:[NSJSONSerialization dataWithJSONObject:res options:0 error:nil] encoding:NSUTF8StringEncoding].UTF8String);
        return 0;
    }
}
#endif
