package app.jarvis.marklv.deck;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;

/** A single-laptop client. The server owns the buttons and paired-device lifetime. */
public final class DeckActivity extends Activity {
    private static final int MIC = 10, FILES = 11;
    private WebView web;
    private LinearLayout fallback;
    private TextView detail;
    private Button retry;
    private Uri origin;
    private PermissionRequest pendingMic;
    private ValueCallback<Uri[]> pendingFiles;
    private boolean foreground;

    private boolean trusted(Uri uri) {
        return uri != null && "https".equals(uri.getScheme()) && origin.getHost().equals(uri.getHost())
            && origin.getPort() == uri.getPort() && uri.getUserInfo() == null;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        origin = Uri.parse(getString(R.string.deck_origin));
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(7, 10, 17));
        root.addView(web, -1, -1);
        fallback = new LinearLayout(this);
        fallback.setOrientation(LinearLayout.VERTICAL);
        fallback.setGravity(Gravity.CENTER);
        fallback.setBackgroundColor(Color.rgb(7, 10, 17));
        fallback.setPadding(36, 20, 36, 20);
        TextView title = new TextView(this);
        title.setText("J A R V I S   /   D E C K");
        title.setTextSize(20);
        title.setTextColor(Color.rgb(96, 220, 255));
        fallback.addView(title);
        detail = new TextView(this);
        detail.setGravity(Gravity.CENTER);
        detail.setTextSize(16);
        detail.setTextColor(Color.WHITE);
        detail.setPadding(12, 30, 12, 30);
        fallback.addView(detail);
        retry = new Button(this);
        retry.setText("Reconnect");
        retry.setOnClickListener(v -> connect());
        fallback.addView(retry);
        root.addView(fallback, -1, -1);
        setContentView(root);

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setUserAgentString(settings.getUserAgentString() + " JarvisDeck/1");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                return !trusted(url) || !("/".equals(url.getPath()) || "/login".equals(url.getPath()));
            }

            @Override public void onPageCommitVisible(WebView view, String url) {
                if (!trusted(Uri.parse(url)) || retry.getVisibility() == View.VISIBLE) return;
                fallback.setVisibility(View.GONE);
                // Android provides immersive mode even on WebViews without the fullscreen API.
                view.evaluateJavascript("var full=document.getElementById('deck-full');if(full)full.hidden=true;", null);
            }

            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) offline(error.getErrorCode() == ERROR_FAILED_SSL_HANDSHAKE);
            }

            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                if (request.isForMainFrame()) offline(false);
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onPermissionRequest(PermissionRequest request) {
                String[] resources = request.getResources();
                if (!foreground || pendingMic != null || !trusted(request.getOrigin()) ||
                        resources.length != 1 || !PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(resources[0])) {
                    request.deny();
                } else if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
                } else {
                    pendingMic = request;
                    requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC);
                }
            }

            @Override public void onPermissionRequestCanceled(PermissionRequest request) {
                if (pendingMic == request) pendingMic = null;
            }

            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> result, FileChooserParams params) {
                if (!foreground || !trusted(Uri.parse(view.getUrl())) || pendingFiles != null) return false;
                Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                if (pick.resolveActivity(getPackageManager()) == null) return false;
                pendingFiles = result;
                startActivityForResult(pick, FILES);
                return true;
            }
        });
        connect();
    }

    private void connect() {
        detail.setText("Connecting to your laptop…");
        fallback.setVisibility(View.VISIBLE);
        retry.setVisibility(View.GONE);
        web.loadUrl(origin.toString() + "/login");
    }

    private void offline(boolean certificate) {
        detail.setText(certificate ? "The laptop certificate could not be verified. Check the phone clock and the installed deck build."
            : "Laptop unavailable. Open JARVIS on your laptop and connect both devices to the same Wi-Fi.");
        fallback.setVisibility(View.VISIBLE);
        retry.setVisibility(View.VISIBLE);
    }

    @Override public void onRequestPermissionsResult(int code, String[] names, int[] results) {
        super.onRequestPermissionsResult(code, names, results);
        if (code != MIC || pendingMic == null) return;
        PermissionRequest request = pendingMic;
        pendingMic = null;
        if (results.length == 1 && results[0] == PackageManager.PERMISSION_GRANTED && trusted(request.getOrigin())) {
            request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
        } else request.deny();
    }

    @Override protected void onActivityResult(int code, int result, Intent intent) {
        super.onActivityResult(code, result, intent);
        if (code != FILES || pendingFiles == null) return;
        ArrayList<Uri> files = new ArrayList<>();
        if (result == RESULT_OK && intent != null) {
            if (intent.getClipData() != null) {
                for (int i = 0; i < intent.getClipData().getItemCount(); ++i) {
                    Uri file = intent.getClipData().getItemAt(i).getUri();
                    if (file != null && "content".equals(file.getScheme())) files.add(file);
                }
            } else if (intent.getData() != null && "content".equals(intent.getData().getScheme())) {
                files.add(intent.getData());
            }
        }
        pendingFiles.onReceiveValue(files.isEmpty() ? null : files.toArray(new Uri[0]));
        pendingFiles = null;
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY |
            View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION);
    }

    @Override public void onBackPressed() {
        web.evaluateJavascript("(function(){var sheet=document.getElementById('deck-sheet');" +
            "if(!sheet)return false;if(!sheet.hidden){document.getElementById('deck-cancel').click();return true;}" +
            "if(document.getElementById('deck').hidden){document.getElementById('deck-back').click();return true;}" +
            "if(document.getElementById('deck').classList.contains('editing')){" +
            "document.getElementById('deck-edit').click();return true;}return false;})()",
            handled -> { if (!"true".equals(handled)) moveTaskToBack(true); });
    }

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
        web.onResume();
    }

    @Override protected void onPause() {
        foreground = false;
        web.evaluateJavascript("if(typeof _stopVoice==='function')_stopVoice();", null);
        web.onPause();
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (pendingFiles != null) pendingFiles.onReceiveValue(null);
        if (pendingMic != null) pendingMic.deny();
        ((ViewGroup)web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }
}
