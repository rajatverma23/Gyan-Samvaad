// No console window next to the app on Windows
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    gyan_samvaad_lib::run()
}
