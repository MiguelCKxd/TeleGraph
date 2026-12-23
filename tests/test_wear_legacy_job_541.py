"""Run the real Legacy JobService with a deterministic JVM scheduler. No Android device or network."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

JAVA = Path(__file__).resolve().parents[1] / 'tools/android/wear_jobs/TelegraphReplyWorker.java'
STUBS = {
    'android.content.Context': 'public class Context { public <T> T getSystemService(Class<T> t){return null;} }',
    'android.content.ComponentName': 'public class ComponentName { public ComponentName(Context c, Class<?> t){} }',
    'android.content.Intent': '''public class Intent {
        String token;
        public Intent putExtra(String k,String v){token=v; return this;}
        public String getStringExtra(String k){return token;}
    }''',
    'android.app.job.JobInfo': '''public class JobInfo {
        public static final int NETWORK_TYPE_ANY=1, BACKOFF_POLICY_EXPONENTIAL=1;
        public static class Builder {
            public Builder(int id, android.content.ComponentName name){}
            public Builder setRequiredNetworkType(int type){return this;}
            public Builder setBackoffCriteria(long ms,int mode){return this;}
            public JobInfo build(){return new JobInfo();}
        }
    }''',
    'android.app.job.JobScheduler': '''public class JobScheduler {
        public static final int RESULT_SUCCESS=1;
        public int enqueue(JobInfo job,JobWorkItem item){return RESULT_SUCCESS;}
    }''',
    'android.app.job.JobWorkItem': '''public class JobWorkItem {
        android.content.Intent intent;
        public JobWorkItem(android.content.Intent i){intent=i;}
        public android.content.Intent getIntent(){return intent;}
    }''',
    'android.app.job.JobService': '''public abstract class JobService extends android.content.Context {
        public abstract boolean onStartJob(JobParameters p);
        public abstract boolean onStopJob(JobParameters p);
        public void jobFinished(JobParameters p,boolean retry){p.retries++;}
    }''',
    'android.app.job.JobParameters': '''public class JobParameters {
        int id;
        public int completed, retries;
        public Runnable duringDequeue;
        java.util.Queue<String> items=new java.util.ArrayDeque<>();
        public JobParameters(int id, String... ids){this.id=id; java.util.Collections.addAll(items,ids);}
        public int getJobId(){return id;}
        public JobWorkItem dequeueWork(){
            org.tgas.push.Probe.runner=Thread.currentThread();
            if(duringDequeue!=null) duringDequeue.run();
            return items.isEmpty()?null:new JobWorkItem(new android.content.Intent().putExtra("action",items.remove()));
        }
        public void completeWork(JobWorkItem item){completed++;}
    }''',
    'org.tgas.push.ReplyDelivery': '''final class ReplyDelivery {
        static final int RETRY=2;
        static int run(android.content.Context c,String id){
            Probe.calls.add(id);
            if(id.equals("hold")) Probe.block();
            return id.equals("retry")?RETRY:0;
        }
    }''',
    'org.tgas.push.Probe': '''import java.util.concurrent.*;
import android.app.job.JobParameters;
public class Probe {
    static final int ID=0x74677270;
    public static volatile Thread runner;
    static CountDownLatch entered=new CountDownLatch(1), released=new CountDownLatch(1);
    static boolean interrupted;
    static java.util.List<String> calls=new java.util.ArrayList<>();
    static void block(){
        entered.countDown();
        try {released.await(3,TimeUnit.SECONDS);}
        catch(InterruptedException stopped){interrupted=true;}
        interrupted |= Thread.currentThread().isInterrupted();
    }
    public static void main(String[] args) throws Exception {
        TelegraphReplyWorker worker=new TelegraphReplyWorker();
        boolean draining=args[0].equals("dequeue"), stop=!args[0].equals("retry");
        JobParameters start=stop?new JobParameters(ID,draining?"first":"hold","second")
                                :new JobParameters(ID,"retry","retry","ok");
        if(draining) start.duringDequeue=Probe::block;
        if(!worker.onStartJob(start)) throw new AssertionError();
        if(stop){
            if(!entered.await(3,TimeUnit.SECONDS)) throw new AssertionError("no worker");
            worker.onStopJob(new JobParameters(ID+1));
            if(!worker.onStopJob(new JobParameters(ID))) throw new AssertionError("lost retry");
            released.countDown();
        }
        for(int i=0;runner==null && i<300;i++) Thread.sleep(10);
        runner.join(3000);
        String result=calls+" completed="+start.completed+" retries="+start.retries;
        if(runner.isAlive() || (stop ? !interrupted || calls.size()!=(draining?0:1) ||
                                     start.completed!=0 || start.retries!=0
                                   : !calls.equals(java.util.Arrays.asList("retry","ok")) ||
                                     start.completed!=1 || start.retries!=1))
            throw new AssertionError(result);
    }
}''',
}


@skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class LegacyJob(TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        sources = []
        for name, body in STUBS.items():
            package, _, simple = name.rpartition('.')
            source = cls.folder / (simple + '.java')
            source.write_text(f'package {package};\n{body}\n')
            sources.append(source)
        subprocess.run(['javac', '-proc:none', '-d', cls.folder, JAVA, *sources], check=True, timeout=30)

    def test_scheduler(self):
        for case in ('delivery', 'dequeue', 'retry'):
            with self.subTest(case=case):
                probe = subprocess.run(['java', '-cp', self.folder, 'org.tgas.push.Probe', case],
                                       capture_output=True, text=True, timeout=10)
                self.assertEqual(probe.returncode, 0, probe.stderr)
