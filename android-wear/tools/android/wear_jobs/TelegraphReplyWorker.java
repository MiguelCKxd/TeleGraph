package org.tgas.push;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.app.job.JobWorkItem;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import java.util.HashSet;

/** Wear has API 30+. The OS durably redelivers unfinished work across process death. */
public final class TelegraphReplyWorker extends JobService {
    private static final int ID = 0x74677270;
    private volatile JobParameters active;
    private volatile Thread thread;

    static void enqueue(Context context, String token) {
        JobInfo job = new JobInfo.Builder(ID, new ComponentName(context, TelegraphReplyWorker.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setBackoffCriteria(30_000, JobInfo.BACKOFF_POLICY_EXPONENTIAL).build();
        JobWorkItem item = new JobWorkItem(new Intent().putExtra("action", token));
        if (context.getSystemService(JobScheduler.class).enqueue(job, item) != JobScheduler.RESULT_SUCCESS) {
            throw new IllegalStateException("Reply job unavailable");
        }
    }

    @Override public boolean onStartJob(JobParameters parameters) {
        active = parameters;
        thread = new Thread(() -> drain(parameters), "telegraph-wear-reply");
        thread.start();
        return true;
    }

    private void drain(JobParameters parameters) {
        HashSet<String> deferred = new HashSet<>();
        try {
            while (active == parameters) {
                JobWorkItem item = parameters.dequeueWork();
                // Stop can arrive during the binder call, before delivery starts.
                if (active != parameters) return;
                if (item == null) {
                    // After completeWork + an empty dequeue the OS finishes the job itself.
                    // Outstanding retries, however, must be rescheduled with their original tokens.
                    if (!deferred.isEmpty() && active == parameters) jobFinished(parameters, true);
                    return;
                }
                String id = item.getIntent().getStringExtra("action");
                if (!deferred.contains(id)) {
                    int result = ReplyDelivery.run(this, id);
                    if (active != parameters) return;
                    if (result == ReplyDelivery.RETRY) deferred.add(id);
                    else parameters.completeWork(item);
                }
            }
        } catch (RuntimeException unavailable) {
            if (active == parameters) jobFinished(parameters, true);
        }
    }

    @Override public boolean onStopJob(JobParameters parameters) {
        // The stop parameters come through a separate binder call. Only one job ID
        // is scheduled by this service. Keep the start object as the drain generation.
        JobParameters running = active;
        if (running != null && running.getJobId() == parameters.getJobId()) {
            active = null;
            Thread worker = thread;
            thread = null;
            if (worker != null) worker.interrupt();
        }
        return true;
    }
}
