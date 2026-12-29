![S5 Unlocker v3.1](s5_unlocker_v31_hero_aaf6400b.png)

**[Open S5 Unlocker](https://rileydeacon.github.io/s5-unlocker/)** · [Get help](https://rileydeacon.github.io/s5-unlocker/#help) · **[Leave a tip ↗](https://buy.stripe.com/5kQ7sMebI3HNfgSfFxgjC00)**

S5 Unlocker is a free, open-source browser tool for the **Panasonic Lumix DC-S5 and DC-S5D running firmware 2.9**. It adds 6K and 3K Open Gate, full-width CinemaScope and other recording modes. It also removes the 30-minute recording limit. Thermal protection still applies.

[Getting started](#getting-started) · [Upgrading](#upgrading) · [Recording modes](#recording-modes) · [Camera plugins](#camera-plugins) · [Shooting tips](#shooting-tips)

## Getting started

1. [Open S5 Unlocker](https://rileydeacon.github.io/s5-unlocker/) in Chrome or Edge on Mac, Windows, Linux or Android.
   - **Windows:** Requires a one-time WinUSB driver via Zadig for the Service Mode device **only** (`USB ID 04DA 2370`). See [Using a Windows PC](https://rileydeacon.github.io/s5-unlocker/#faq-windows-zadig).
   - **Linux:** Requires a one-time `udev` permission rule for `04da:2370`. See [Using Linux](https://rileydeacon.github.io/s5-unlocker/#faq-linux-udev).
2. Follow the guide to start the camera in Service Mode and connect it with a USB-C data cable.
3. Choose how long you want the unlock to last, then select your recording modes.

| Choose | What happens |
| --- | --- |
| **Temporary** | Try the modes without writing to flash. Removing the battery clears the unlock. |
| **Always On** | Installs a small helper in flash so the unlock survives battery changes and automatically includes SD plugin support. You can remove Always On with the web tool. |

S5 Unlocker is an independent community project. Panasonic does not endorse or support it. Use it at your own risk.

**Working offline?** [Download S5 Unlocker 3.1.1](https://rileydeacon.github.io/s5-unlocker/S5-Unlocker-3.1.1.zip), unzip it and open `index.html` in desktop Chrome or Edge.

## Upgrading

Back up your SD card first. You can upgrade to the latest **3.1.1** release without downloading an older installer.

- **3.1 or early 3.1.1 with Always On** — [Download the latest plugin pack](https://rileydeacon.github.io/s5-unlocker/downloads/S5-Plugin-Pack.zip). Replace `S5UCORE.BIN` and `ARIA.S5P` in the card’s `S5PLUG` folder (early 3.1.1 cards only need the updated `S5UCORE.BIN` for the AREA 14 highlight fix). Keep your settings and saved looks. There’s no need to reinstall on the camera.
- **3.0 or earlier Always On** — Select a factory recording mode, wait for card activity to stop, switch off, unplug USB-C, remove both SD cards and remove the battery for 5 seconds. Reinsert the battery, leave both slots empty and start in Service Mode. Then open the [current web tool](https://rileydeacon.github.io/s5-unlocker/). When it shows **Always On is installed**, choose **Update or change setup** and select every mode you want to keep. You don’t need to uninstall first. If you use plugins, follow the [SD card setup guide](https://rileydeacon.github.io/s5-unlocker/downloads/).
- **Temporary installations** — Follow the [setup steps](#getting-started) again with the current web tool.

If the tool reports unknown software or an incomplete save, stop and [get help](https://rileydeacon.github.io/s5-unlocker/#help).

<details>
<summary><strong>Download an older installer</strong></summary>

Select a version to download its HTML file, then open the file in **desktop Chrome or Edge** (local HTML files cannot use WebUSB on Android). Historical installers are preserved as originally published and may lack fixes, lack camera support, or contain obsolete links and support instructions. The downloads don’t include SD plugins.

| Series | Download HTML |
| --- | --- |
| 3.x | [3.1](https://rileydeacon.github.io/s5-unlocker/versions.html?v=3.1) · [3.0](https://rileydeacon.github.io/s5-unlocker/versions.html?v=3.0) |
| 2.x | [2.6.2](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.6.2) · [2.6.1](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.6.1) · [2.6](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.6) · [2.5.2](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.5.2) · [2.5.1](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.5.1) · [2.5](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.5) · [2.4](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.4) · [2.3](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.3) · [2.2.1](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.2.1) · [2.2](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.2) · [2.1](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.1) · [2.0](https://rileydeacon.github.io/s5-unlocker/versions.html?v=2.0) |
| 1.x | [1.7](https://rileydeacon.github.io/s5-unlocker/versions.html?v=1.7) · [1.6](https://rileydeacon.github.io/s5-unlocker/versions.html?v=1.6) · [1.5](https://rileydeacon.github.io/s5-unlocker/versions.html?v=1.5) · [1.4](https://rileydeacon.github.io/s5-unlocker/versions.html?v=1.4) · [1.3](https://rileydeacon.github.io/s5-unlocker/versions.html?v=1.3) · [1.2](https://rileydeacon.github.io/s5-unlocker/versions.html?v=1.2) |

[Browse all versions](https://rileydeacon.github.io/s5-unlocker/versions.html) · [Release notes and plugin packs](https://github.com/rileydeacon/s5-unlocker/releases)

</details>

## Recording modes

Open Gate uses the full 3:2 sensor. CinemaScope uses the full width for a 2.4:1 image with letterboxing in live view. Both record 10-bit 4:2:0 HEVC.

| Mode | Resolution | Frame rates |
| --- | --- | --- |
| Open Gate | 6K, 4.6K, 4.2K, 3.84K or 2.88K | 23.98p, 24p or 25p |
| 3K Open Gate | 2880 × 1920 with 2×2 pixel binning | 24p, 48p or 59.94p (NTSC) · 25p or 50p (PAL) |
| CinemaScope | 6K, 4K, 3.8K or 2.88K | 23.98p, 24p or 25p |
| High-speed CinemaScope | 4096 × 1664 (NTSC) · 3840 × 1664 (PAL) | 48p (NTSC) · 50p (PAL) |

Open Gate offers 72, 100, 150 and 200 Mbps. In PAL, CinemaScope 50p uses the **4K 50p** menu slot and CinemaScope 25p uses **5.9K 25p**.

<details>
<summary>More recording and monitoring options</summary>

- **ALL-I (NTSC)** — Record C4K, 4K UHD or 4:3 anamorphic at 400 Mbps, or 1080p at 200 Mbps. Frame rate options include 23.98p, 24p, 29.97p and 59.94p. Use a V60 or V90 card for 400 Mbps.
- **True 24p (NTSC)** — Record C4K, 4K UHD or 4:3 anamorphic in 10-bit 4:2:2 at 150 Mbps.
- **1080p slow motion (NTSC)** — The 23.98p S&Q modes record 10-bit 4:2:2 even though the menu badge shows 8-bit 4:2:0.
- **Super 35** — Record 4K UHD at 48p with an APS-C crop in 10-bit 4:2:0 HEVC at 72, 100, 150 or 200 Mbps.
- **Noise reduction and sharpening** — The 0% option disables temporal noise reduction globally. In V-Log, set noise reduction and sharpening to `0` to turn them off or `+0.5` to `+10` for the stock controls.
- **Monitoring** — Add 1.65× and 1.25× anamorphic de-squeeze to live view or force HDMI output to 1080p.

</details>

## Camera plugins

Plugins require **Always On** (included automatically in 3.1.1). Follow the [SD card setup guide](https://rileydeacon.github.io/s5-unlocker/downloads/) and keep the core and all five plugins from the [3.1.1 pack](https://rileydeacon.github.io/s5-unlocker/downloads/S5-Plugin-Pack.zip) together.

Insert the plugin card before turning on the camera. **After each cold boot or battery swap**, open **Menu → Video → Rec Quality** once, then return to standby. You can leave the recording mode unchanged.

| Plugin | What it does |
| --- | --- |
| Synchro Scan | Adjust shutter frequency in 0.1 Hz steps. |
| Gyroflow | Save motion data alongside your clips for stabilization in post. |
| ARIA Log | Add a log profile in My Photo Style 1 while keeping regular V-Log available. |
| False Colour | Check exposure on the LCD using a colour overlay. |
| AREA 14 | Load looks you create in the open-source [AREA 14 editor](https://rileydeacon.github.io/s5-unlocker/#area14). |

<details>
<summary>Plugin controls and setup tips</summary>

- **Synchro Scan** — Use ANGLE/ISO and set Fn2 to **Off (Disable Press and Hold)**. In standby, hold Fn2 and turn the top rear dial. After switching modes, wait for the Hz badge.
- **Gyroflow** — Turn off in-body, lens and electronic stabilization before recording. The log omits those corrections. If a clip has no matching `.gcsv` file, check `S5PLUG` for `GYRO_####.gcsv`. Check timing and coverage on long takes.
- **ARIA Log** — Reset My Photo Style 1, set its base to V-Log and press **DISP / Save**.
- **False Colour** — Load `ARIA_FC.VLT` for ARIA or `VLOG_FC.VLT` for V-Log into SET4. Choose Vlog_709 or SET1–3 for monitoring. If the LCD only switches between Vlog_709 and plain log, open **Rec Quality** once to start the plugins. Leave HDMI View Assist unchanged.
- **AREA 14** — Free, open-source 14-bit colour editor. You can edit and export `.area14`/`.BIN` looks in any browser without a camera; live WebUSB preview and saving to the camera require S5 Unlocker 3.1.1 Always On, the matching SD plugin pack, and desktop Chrome or Edge. [Open Web AREA 14](https://rileydeacon.github.io/s5-unlocker/area14/). Existing packaged downloads and personal licenses continue to work offline.

</details>

## Shooting tips

- **Check the recording format** in **Menu → Video → Rec Quality**. Read the text below the mode because some icons still show the original format.
- **Use a V60 or V90 card** for sustained recording above 200 Mbps.
- **At lower bitrates**, the remaining time display still assumes 200 Mbps. It counts down more slowly as you record.
- **Before removing the battery in Temporary mode**, switch back to a factory recording mode. If Rec Quality appears empty afterward, enter live view, press **Q** and choose a recording mode on the touchscreen. If that fails, use **Reset Rec Settings** in the Setup menu.

<details>
<summary>Rolling shutter readout times</summary>

| Mode | Readout |
| -------------------------------------- | ---------------: |
| Open Gate 23.98p | 30.9 ms |
| Open Gate True 24.00p / PAL 25p | 26.5 ms |
| 3K Open Gate 24.00p / 25.00p (PAL) | ≈15.5 ms |
| 3K Open Gate 48.00p | 14.8 ms |
| 3K Open Gate 50.00p (PAL) | 12.8 ms |
| 3K Open Gate 59.94p | 12.4 ms |
| CinemaScope 23.98p / 24.00p / 25p | 14.9–15.0 ms |
| CinemaScope High-FPS (48p / 50p) | 15.0–15.5 ms |

</details>

John Druzbik’s [free matching LUTs and comparisons](https://johndruzbik.com/blog/five-camera-color-matrix-remapping/) help match S5 footage to the Blackmagic Cinema Camera 6K.

## For developers

- Edit [Web AREA 14](docs/area14/) directly (zero build step) or explore [LIMAT research](labs/limat/).
- Use the [released SDK](sdk/SDK_3_1.md) for 3.1.1 plugins. Try the [v3.5 SDK preview](labs/sdk/) offline.
- Read [Contributing & Maintaining](CONTRIBUTING.md) or list an independent plugin in the [community directory](community/).

<details>
<summary>Build the stable camera plugins</summary>

Works on macOS (Xcode command line tools) and Linux or Windows (`arm-none-eabi-gcc` or LLVM `clang` + `ld.lld`). Run `python3 -B source/build.py` from the repository root, or build a single plugin:

```sh
python3 -B sdk/pack_s5p.py source/v3/plugins/synchro.c --name synchro --flags 0x11 --out .build/SYNCHRO.S5P
```

See the [plugin examples](source/v3/plugins/) and [ABI header](sdk/s5p_abi.h) for extensions through 1.3 and documented Stage-2 limits. The AREA 14 preview protocol is `0x0109`.

[Earlier SDK and examples](https://github.com/rileydeacon/s5-unlocker/tree/v3.0/sdk)

</details>

## Credits

Created by [Riley Deacon](https://rileydeacon.com). Thanks to John Druzbik for contributing to 0% noise reduction and sharpening, and Shueib Dahir for PAL testing.

[Open S5 Unlocker](https://rileydeacon.github.io/s5-unlocker/) · [Get help](https://rileydeacon.github.io/s5-unlocker/#help) · [Report an issue](https://github.com/rileydeacon/s5-unlocker/issues) · [Security](SECURITY.md) · [MIT license](LICENSE) · [Third-party notices](NOTICES.md)
