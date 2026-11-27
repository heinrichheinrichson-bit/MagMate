package at.magmate.mobile;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.hardware.Camera;
import android.os.Bundle;
import android.view.Gravity;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.widget.LinearLayout;
import android.widget.TextView;

import com.google.zxing.BinaryBitmap;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@SuppressWarnings("deprecation")
public final class ScanActivity extends Activity implements SurfaceHolder.Callback {
    private final ExecutorService decoder = Executors.newSingleThreadExecutor();
    private Camera camera;
    private SurfaceHolder surface;
    private TextView instruction;
    private boolean foreground;
    private int previewWidth;
    private int previewHeight;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xff102b33);
        getWindow().setNavigationBarColor(0xff102b33);
        LinearLayout content = new LinearLayout(this);
        content.setBackgroundColor(0xff102b33);
        content.setOrientation(LinearLayout.VERTICAL);

        instruction = new TextView(this);
        instruction.setText("Kamera auf ein MagMate-QR-Etikett richten");
        instruction.setTextColor(Color.WHITE);
        instruction.setTextSize(18);
        instruction.setGravity(Gravity.CENTER);
        instruction.setPadding(12, 28, 12, 28);
        content.addView(instruction, new LinearLayout.LayoutParams(-1, -2));

        SurfaceView preview = new SurfaceView(this);
        preview.getHolder().addCallback(this);
        content.addView(preview, new LinearLayout.LayoutParams(-1, 0, 1));

        android.widget.Button cancel = new android.widget.Button(this);
        cancel.setText("Zurück zur manuellen Eingabe");
        cancel.setAllCaps(false);
        cancel.setOnClickListener(view -> finish());
        content.addView(cancel, new LinearLayout.LayoutParams(-1, -2));
        setContentView(content);
    }

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
        open();
    }

    @Override protected void onPause() {
        foreground = false;
        close();
        super.onPause();
    }

    @Override protected void onDestroy() {
        decoder.shutdownNow();
        super.onDestroy();
    }

    @Override public void surfaceCreated(SurfaceHolder holder) { surface = holder; open(); }
    @Override public void surfaceDestroyed(SurfaceHolder holder) { surface = null; close(); }
    @Override public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {}

    private void open() {
        if (!foreground || surface == null || camera != null || isFinishing()) return;
        try {
            Camera.CameraInfo info = new Camera.CameraInfo();
            int index = 0;
            for (int i = 0; i < Camera.getNumberOfCameras(); i++) {
                Camera.getCameraInfo(i, info);
                if (info.facing == Camera.CameraInfo.CAMERA_FACING_BACK) { index = i; break; }
            }
            Camera.getCameraInfo(index, info);
            camera = Camera.open(index);
            Camera.Parameters params = camera.getParameters();
            if (params.getSupportedFocusModes() != null && params.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE))
                params.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
            Camera.Size chosen = params.getPreviewSize();
            for (Camera.Size size : params.getSupportedPreviewSizes()) {
                if (size.width <= 1280 && (chosen.width > 1280 || size.width * size.height > chosen.width * chosen.height))
                    chosen = size;
            }
            params.setPreviewSize(chosen.width, chosen.height);
            params.setPreviewFormat(android.graphics.ImageFormat.NV21);
            camera.setParameters(params);
            Camera.Size configured = camera.getParameters().getPreviewSize();
            previewWidth = configured.width;
            previewHeight = configured.height;
            int rotation = getWindowManager().getDefaultDisplay().getRotation();
            int degrees = rotation == Surface.ROTATION_90 ? 90 : rotation == Surface.ROTATION_180 ? 180 : rotation == Surface.ROTATION_270 ? 270 : 0;
            int angle = info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT ?
                (360 - (info.orientation + degrees) % 360) % 360 : (info.orientation - degrees + 360) % 360;
            camera.setDisplayOrientation(angle);
            camera.setPreviewDisplay(surface);
            camera.startPreview();
            next(camera);
        } catch (Exception error) {
            android.util.Log.w("MagMate", "Kamerastart fehlgeschlagen", error);
            close();
            instruction.setText("Kamera konnte nicht geöffnet werden. Bitte den Code manuell eingeben.");
        }
    }

    private void next(Camera source) {
        source.setOneShotPreviewCallback((bytes, from) -> {
            if (!foreground || from != camera || decoder.isShutdown()) return;
            int width = previewWidth, height = previewHeight;
            decoder.execute(() -> {
                String value = decode(bytes, width, height);
                runOnUiThread(() -> {
                    if (!foreground || from != camera || isFinishing()) return;
                    if (value == null) next(from);
                    else {
                        setResult(RESULT_OK, new Intent().putExtra("code", value));
                        finish();
                    }
                });
            });
        });
    }

    static String decode(byte[] luma, int width, int height) {
        PlanarYUVLuminanceSource image = new PlanarYUVLuminanceSource(luma, width, height, 0, 0, width, height, false);
        try {
            return new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(image))).getText();
        } catch (com.google.zxing.ReaderException ignored) {
            return null;
        }
    }

    private void close() {
        Camera current = camera;
        camera = null;
        if (current != null) {
            try {
                current.setPreviewCallback(null);
                current.stopPreview();
            } catch (RuntimeException ignored) {
                // The surface may already have been detached.
            } finally {
                current.release();
            }
        }
    }
}

