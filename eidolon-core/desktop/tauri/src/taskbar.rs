// ==========================================================
// Projet      : Eidolon Core
// Organisation: Eidolon Core Technologies (ECT)
// Fichier     : taskbar.rs
// Description : Identité Windows et relance du compagnon depuis la barre des tâches
// Standard    : Eidolon Presentation Standard v1
// ==========================================================
use std::path::Path;
use windows::core::{w, GUID, Result};
use windows::Win32::Foundation::{HWND, PROPERTYKEY};
use windows::Win32::System::Com::StructuredStorage::{
    PropVariantChangeType, PROPVARIANT, PVCHF_DEFAULT,
};
use windows::Win32::System::Variant::VT_LPWSTR;
use windows::Win32::UI::Shell::PropertiesSystem::{IPropertyStore, SHGetPropertyStoreForWindow};
use windows::Win32::UI::Shell::SetCurrentProcessExplicitAppUserModelID;

const APP_ID: &str = "ECT.Eidolon.Desktop";
const FORMAT: GUID = GUID::from_u128(0x9f4c2855_9f79_4b39_a8d0_e1d42de1d5f3);
const IDS: [u32; 4] = [2, 3, 4, 5];
fn key(pid: u32) -> PROPERTYKEY { PROPERTYKEY { fmtid: FORMAT, pid } }

pub fn process_identity() -> Result<()> {
    unsafe { SetCurrentProcessExplicitAppUserModelID(w!("ECT.Eidolon.Desktop")) }
}

fn relaunch(exe: &Path) -> std::io::Result<(String, String)> {
    let value = exe.to_str().ok_or_else(|| std::io::Error::other("TASKBAR_PATH_INVALID"))?;
    if !exe.is_absolute() || value.contains(['"', '\0', '\n', '\r']) {
        return Err(std::io::Error::other("TASKBAR_PATH_INVALID"));
    }
    // Executable paths cannot contain quotes or end with a directory separator.
    // No URL, credential or caller-supplied argument is included in the relaunch command.
    Ok((format!("\"{value}\""), format!("{value},0")))
}

fn set_text(store: &IPropertyStore, pid: u32, text: &str) -> Result<()> {
    let source = PROPVARIANT::from(text);
    let mut value = PROPVARIANT::default();
    unsafe {
        PropVariantChangeType(&mut value, &source, PVCHF_DEFAULT, VT_LPWSTR)?;
        store.SetValue(&key(pid), &value)
    }
}

pub fn configure(hwnd: HWND, exe: &Path) -> std::result::Result<(), Box<dyn std::error::Error>> {
    let (command, icon) = relaunch(exe)?;
    let store: IPropertyStore = unsafe { SHGetPropertyStoreForWindow(hwnd)? };
    let result = (|| -> Result<()> {
        set_text(&store, 2, &command)?;
        set_text(&store, 3, &icon)?;
        set_text(&store, 4, "Eidolon")?;
        // Set the explicit identity last, after all required relaunch properties.
        set_text(&store, 5, APP_ID)
    })();
    if result.is_err() { clear(hwnd); }
    result?;
    Ok(())
}

pub fn clear(hwnd: HWND) {
    if let Ok(store) = unsafe { SHGetPropertyStoreForWindow::<IPropertyStore>(hwnd) } {
        for pid in IDS { let _ = unsafe { store.SetValue(&key(pid), &PROPVARIANT::default()) }; }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use windows::Win32::System::Com::{CoInitializeEx, CoUninitialize, COINIT_APARTMENTTHREADED};
    use windows::Win32::UI::WindowsAndMessaging::{CreateWindowExW, DestroyWindow, WINDOW_EX_STYLE, WS_OVERLAPPED};

    #[test]
    fn relaunch_quotes_the_executable_without_arguments() {
        let exe = Path::new(r"C:\Users\David & famille\Eidolon\Eidolon-compagnon.exe");
        let (command, icon) = relaunch(exe).unwrap();
        assert_eq!(command, format!("\"{}\"", exe.display()));
        assert_eq!(icon, format!("{},0", exe.display()));
        assert!(relaunch(Path::new("relative.exe")).is_err());
        assert!(relaunch(Path::new("C:\\bad\"path.exe")).is_err());
    }

    #[test]
    fn window_properties_roundtrip_and_clear() {
        unsafe {
            CoInitializeEx(None, COINIT_APARTMENTTHREADED).ok().unwrap();
            let hwnd = CreateWindowExW(WINDOW_EX_STYLE::default(), w!("STATIC"), w!("Eidolon test"),
                WS_OVERLAPPED, 0, 0, 100, 100, None, None, None, None).unwrap();
            let exe = Path::new(r"C:\Eidolon test\Eidolon-compagnon.exe");
            configure(hwnd, exe).unwrap();
            let store: IPropertyStore = SHGetPropertyStoreForWindow(hwnd).unwrap();
            for (pid, expected) in [(2, relaunch(exe).unwrap().0), (3, relaunch(exe).unwrap().1),
                (4, "Eidolon".to_owned()), (5, APP_ID.to_owned())] {
                let value = store.GetValue(&key(pid)).unwrap();
                assert_eq!(value.to_string(), expected);
                assert_eq!(value.vt(), VT_LPWSTR);
            }
            clear(hwnd);
            for pid in IDS { assert!(store.GetValue(&key(pid)).unwrap().is_empty()); }
            drop(store);
            DestroyWindow(hwnd).unwrap();
            CoUninitialize();
        }
    }
}
