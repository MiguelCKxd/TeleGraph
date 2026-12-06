package org.tgas.push;

import android.content.Context;
import androidx.work.Worker;
import androidx.work.WorkerParameters;
import androidx.work.Constraints;
import androidx.work.Data;
import androidx.work.ExistingWorkPolicy;
import androidx.work.NetworkType;
import androidx.work.OneTimeWorkRequest;
import androidx.work.WorkManager;
import java.util.concurrent.TimeUnit;

public final class TelegraphReplyWorker extends Worker {
    public TelegraphReplyWorker(Context context, WorkerParameters parameters) {
        super(context, parameters);
    }

    static void enqueue(Context context, String id) throws Exception {
        OneTimeWorkRequest work = new OneTimeWorkRequest.Builder(TelegraphReplyWorker.class)
                .setInputData(new Data.Builder().putString("action", id).build())
                .setConstraints(new Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build();
        WorkManager.getInstance(context).enqueueUniqueWork("telegraph-reply-" + id, ExistingWorkPolicy.KEEP, work)
                .getResult().get(6, TimeUnit.SECONDS);
    }

    @Override public Result doWork() {
        int result = ReplyDelivery.run(getApplicationContext(), getInputData().getString("action"));
        if (result == ReplyDelivery.SENT) return Result.success();
        if (result == ReplyDelivery.REJECTED) return Result.failure();
        return Result.retry();
    }
}
