package at.magmate.mobile;

import android.app.Activity;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.pdf.PdfDocument;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.ParcelFileDescriptor;
import android.print.PageRange;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintDocumentInfo;
import android.print.PrintManager;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.qrcode.QRCodeWriter;

import java.io.FileOutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

final class LabelPrinter {
    private static final int PER_PAGE = 16;
    private final Activity activity;
    private final List<Map.Entry<String, String>> labels;

    LabelPrinter(Activity activity, Map<String, String> codes) {
        this.activity = activity;
        labels = new ArrayList<>(codes.entrySet());
    }

    void print() {
        PrintManager manager = activity.getSystemService(PrintManager.class);
        if (manager == null) {
            android.widget.Toast.makeText(activity, "Druckdienst nicht verfügbar.", android.widget.Toast.LENGTH_LONG).show();
            return;
        }
        manager.print("MagMate QR-Testetiketten", new PrintDocumentAdapter() {
            @Override public void onLayout(PrintAttributes oldAttributes, PrintAttributes attributes, CancellationSignal cancel,
                    LayoutResultCallback callback, Bundle extras) {
                if (cancel.isCanceled()) { callback.onLayoutCancelled(); return; }
                callback.onLayoutFinished(new PrintDocumentInfo.Builder("MagMate-QR-Testetiketten.pdf")
                    .setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT).setPageCount(pages()).build(),
                    !attributes.equals(oldAttributes));
            }

            @Override public void onWrite(PageRange[] ranges, ParcelFileDescriptor destination, CancellationSignal cancel,
                    WriteResultCallback callback) {
                List<PageRange> written = new ArrayList<>();
                PdfDocument document = new PdfDocument();
                try (FileOutputStream file =
                         new ParcelFileDescriptor.AutoCloseOutputStream(destination)) {
                    for (int i = 0; i < pages(); i++) {
                        if (cancel.isCanceled()) { callback.onWriteCancelled(); return; }
                        boolean requested = false;
                        for (PageRange range : ranges) {
                            if (i >= range.getStart() && i <= range.getEnd()) { requested = true; break; }
                        }
                        if (!requested) continue;
                        PdfDocument.Page page = document.startPage(new PdfDocument.PageInfo.Builder(595, 842, i + 1).create());
                        try { paintPage(page.getCanvas(), i); }
                        finally { document.finishPage(page); }
                        written.add(new PageRange(i, i));
                    }
                    document.writeTo(file);
                    if (cancel.isCanceled()) callback.onWriteCancelled();
                    else callback.onWriteFinished(written.toArray(new PageRange[0]));
                } catch (Exception error) {
                    callback.onWriteFailed("Die QR-Etiketten konnten nicht als PDF ausgegeben werden.");
                } finally {
                    document.close();
                }
            }
        }, new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4)
            .setColorMode(PrintAttributes.COLOR_MODE_MONOCHROME).build());
    }

    private int pages() { return (labels.size() + PER_PAGE - 1) / PER_PAGE; }

    private void paintPage(Canvas canvas, int page) throws Exception {
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setColor(Color.BLACK);
        paint.setTypeface(Typeface.DEFAULT_BOLD);
        paint.setTextSize(22);
        canvas.drawText("MagMate · QR-Testetiketten", 31, 43, paint);
        paint.setTypeface(Typeface.DEFAULT);
        paint.setTextSize(11);
        canvas.drawText("Fachcode filtert Varianten. Artikelcode wählt eine Variante.", 31, 62, paint);
        int from = page * PER_PAGE;
        for (int i = from; i < Math.min(from + PER_PAGE, labels.size()); i++) {
            int slot = i - from;
            int left = 29 + (slot % 4) * 136, top = 83 + (slot / 4) * 163;
            Map.Entry<String, String> entry = labels.get(i);
            paint.setColor(0xff999999);
            paint.setStyle(Paint.Style.STROKE);
            canvas.drawRect(left, top, left + 129, top + 153, paint);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(Color.BLACK);
            BitMatrix qr = new QRCodeWriter().encode(entry.getKey(), BarcodeFormat.QR_CODE, 0, 0);
            float unit = 100f / qr.getWidth();
            for (int y = 0; y < qr.getHeight(); y++) {
                for (int x = 0; x < qr.getWidth(); x++) {
                    if (qr.get(x, y)) canvas.drawRect(left + 14 + x * unit, top + 3 + y * unit,
                        left + 14 + (x + 1) * unit, top + 3 + (y + 1) * unit, paint);
                }
            }
            paint.setTypeface(Typeface.DEFAULT_BOLD);
            paint.setTextSize(12);
            center(canvas, paint, entry.getKey(), left, top + 116);
            paint.setTypeface(Typeface.DEFAULT);
            paint.setTextSize(9);
            center(canvas, paint, entry.getValue(), left, top + 135);
        }
    }

    private void center(Canvas canvas, Paint paint, String caption, int left, int baseline) {
        canvas.drawText(caption, left + (129 - paint.measureText(caption)) / 2, baseline, paint);
    }
}

