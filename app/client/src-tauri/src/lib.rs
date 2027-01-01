//! The app's shell: one window that shows the app's own screens. Everything else is in the screens,
//! which talk to the app server over HTTPS.

use tauri::Manager;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .setup(|app| {
            #[cfg(target_os = "linux")]
            if let Some(window) = app.get_webview_window("main") {
                linux::allow_microphone(&window);
            }
            #[cfg(not(target_os = "linux"))]
            let _ = app;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("the app could not start");
}

#[cfg(target_os = "linux")]
mod linux {
    use webkit2gtk::glib::prelude::Cast;
    use webkit2gtk::{
        PermissionRequestExt, SettingsExt, UserMediaPermissionRequest, UserMediaPermissionRequestExt, WebViewExt,
    };

    /// WebKitGTK refuses the microphone unless the app allows it. Only the microphone is allowed:
    /// not the camera, and no other permission. With GYAN_APP_FAKE_MIC=1 (the automated test),
    /// WebKit's made-up microphone stands in for a real one.
    pub fn allow_microphone(window: &tauri::WebviewWindow) {
        let fake = std::env::var("GYAN_APP_FAKE_MIC").as_deref() == Ok("1");
        let _ = window.with_webview(move |webview| {
            let view = webview.inner();
            if let Some(settings) = WebViewExt::settings(&view) {
                settings.set_enable_media_stream(true);
                settings.set_enable_mock_capture_devices(fake);
            }
            view.connect_permission_request(|_, request| {
                let microphone_only = request
                    .downcast_ref::<UserMediaPermissionRequest>()
                    .is_some_and(|media| media.is_for_audio_device() && !media.is_for_video_device());
                if microphone_only {
                    request.allow();
                } else {
                    request.deny();
                }
                true
            });
        });
    }
}
