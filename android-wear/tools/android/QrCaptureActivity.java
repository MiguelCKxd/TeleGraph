package org.tgas.qr;

import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.drawable.GradientDrawable;
import android.hardware.Camera;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.ScaleGestureDetector;
import android.widget.FrameLayout;
import android.widget.TextView;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.LuminanceSource;
import com.google.zxing.ReaderException;
import com.google.zxing.RGBLuminanceSource;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;
import com.journeyapps.barcodescanner.CaptureActivity;
import com.journeyapps.barcodescanner.DecoratedBarcodeView;
import com.journeyapps.barcodescanner.camera.CameraInstance;
import com.journeyapps.barcodescanner.camera.CameraParametersCallback;
import java.util.Collections;
import java.util.Map;

/**
 * The camera and gallery use the same bundled, offline QR decoder.
 * 4.2: two fingers zoom the camera, and a round button turns the flashlight on and off.
 */
public final class QrCaptureActivity extends CaptureActivity {
    /** The intent extra with the flashlight button's spoken name, in the app's language. */
    public static final String TORCH_LABEL = "TG_TORCH_LABEL";
    private static final int TORCH_SIZE_DP = 56;
    private static final int TORCH_MARGIN_DP = 28;
    /** How far one pinch moves the zoom: a whole spread of the fingers goes about half the way. */
    private static final float ZOOM_SPEED = 0.6f;

    private DecoratedBarcodeView scanner;
    private ScaleGestureDetector pinch;
    private boolean torchOn;
    /** The zoom as a share of the camera's most, 0 to 1. */
    private float zoom;

    @Override
    protected DecoratedBarcodeView initializeContent() {
        scanner = super.initializeContent();
        pinch = new ScaleGestureDetector(this, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            @Override
            public boolean onScale(ScaleGestureDetector detector) {
                zoom = Math.max(0f, Math.min(1f, zoom + (detector.getScaleFactor() - 1f) * ZOOM_SPEED));
                applyZoom();
                return true;
            }
        });
        if (scannerHasTorch()) addTorchButton();
        return scanner;
    }

    /**
     * 4.3: whether the camera the scanner opens (the first back camera, else the first camera) has a flash.
     * The device-wide FEATURE_CAMERA_FLASH may come from another camera, and turning on a torch that the open
     * camera lacks closed the app; without one the button is simply not shown.
     */
    private boolean scannerHasTorch() {
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_FLASH)) return false;
        try {
            CameraManager cameras = (CameraManager) getSystemService(CAMERA_SERVICE);
            if (cameras == null) return false;
            String first = null, back = null;
            for (String id : cameras.getCameraIdList()) {
                if (first == null) first = id;
                Integer facing = cameras.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING);
                if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) { back = id; break; }
            }
            String used = back != null ? back : first;
            if (used == null) return false;
            Boolean flash = cameras.getCameraCharacteristics(used).get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            return Boolean.TRUE.equals(flash);
        } catch (Exception unavailable) {  // CameraAccessException, a missing or busy camera service
            return false;
        }
    }

    private void addTorchButton() {
        float density = getResources().getDisplayMetrics().density;
        TextView torch = new TextView(this);
        torch.setText("\uD83D\uDD26");
        torch.setTextSize(24);
        torch.setGravity(Gravity.CENTER);
        GradientDrawable round = new GradientDrawable();
        round.setShape(GradientDrawable.OVAL);
        round.setColor(0x66000000);
        torch.setBackground(round);
        String label = getIntent().getStringExtra(TORCH_LABEL);
        torch.setContentDescription(label != null ? label : "Flashlight");
        torch.setOnClickListener(view -> {
            torchOn = !torchOn;
            try {
                if (torchOn) scanner.setTorchOn(); else scanner.setTorchOff();
            } catch (RuntimeException refused) {  // the camera turned the torch down: leave the button off
                torchOn = false;
                view.setVisibility(android.view.View.GONE);
                return;
            }
            round.setColor(torchOn ? 0xCCFFFFFF : 0x66000000);
            view.setSelected(torchOn);
        });
        int side = Math.round(TORCH_SIZE_DP * density);
        FrameLayout.LayoutParams place = new FrameLayout.LayoutParams(side, side, Gravity.BOTTOM | Gravity.END);
        place.setMargins(0, 0, Math.round(TORCH_MARGIN_DP * density), Math.round(TORCH_MARGIN_DP * density * 3));
        scanner.addView(torch, place);
    }

    private void applyZoom() {
        CameraInstance camera = scanner.getBarcodeView().getCameraInstance();
        if (camera == null) return;
        final float share = zoom;
        camera.changeCameraParameters(new CameraParametersCallback() {
            @Override
            public Camera.Parameters changeCameraParameters(Camera.Parameters parameters) {
                if (parameters.isZoomSupported()) parameters.setZoom(Math.round(share * parameters.getMaxZoom()));
                return parameters;
            }
        });
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent event) {
        if (pinch != null) pinch.onTouchEvent(event);
        return super.dispatchTouchEvent(event);
    }
    public static String readImage(String path) {
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(path, options);
        if (options.outWidth <= 0 || options.outHeight <= 0) return null;
        options.inSampleSize = 1;
        while (Math.max(options.outWidth, options.outHeight) / options.inSampleSize > 2048) {
            options.inSampleSize *= 2;
        }
        options.inJustDecodeBounds = false;
        Bitmap bitmap = BitmapFactory.decodeFile(path, options);
        if (bitmap == null) return null;
        int width = bitmap.getWidth();
        int height = bitmap.getHeight();
        int[] pixels = new int[width * height];
        try {
            bitmap.getPixels(pixels, 0, width, 0, 0, width, height);
        } finally {
            bitmap.recycle();
        }
        LuminanceSource source = new RGBLuminanceSource(width, height, pixels);
        Map<DecodeHintType, ?> hints = Collections.singletonMap(DecodeHintType.TRY_HARDER, true);
        QRCodeReader reader = new QRCodeReader();
        for (LuminanceSource luminance : new LuminanceSource[] {source, source.invert()}) {
            try {
                return reader.decode(new BinaryBitmap(new HybridBinarizer(luminance)), hints).getText();
            } catch (ReaderException unreadable) {
                reader.reset();
            }
        }
        return null;
    }
}
