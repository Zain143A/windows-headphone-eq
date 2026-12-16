# ðŸŽ§ Headphone EQ: Free Equalizer & Bass Booster for Windows 11 / 10

**Make cheap headphones sound good.** Headphone EQ is a free, open-source, **system-wide equalizer for Windows**. If your headphones sound **thin, tinny, muddy or lack bass**, turn the **Bass**, **Mid**, **Clarity** and **Treble** knobs, or pick a ready-made profile. The EQ applies to **every app**: Spotify, YouTube, Netflix, games, Discord and the browser.

![Headphone EQ, a Windows equalizer with rotary bass and treble knobs](docs/screenshot.png)

It's a modern front-end for the [Equalizer APO](https://sourceforge.net/projects/equalizerapo/) audio engine, so you get Equalizer APO's sound quality without editing text config files.

---

## âœ¨ Features

- ðŸŽ›ï¸ **Rotary knobs with 1 dB detents** for **Bass**, **Mid**, **Clarity** and **Treble**. Drag in a circle to turn them, scroll to step, double-click to reset.
- ðŸ“ˆ **Live frequency-response graph**. Drag the 10 band dots (31 Hzâ€“16 kHz) to fine-tune.
- ðŸŽšï¸ **14 built-in EQ presets**: Headphone Fix, Bass Boost, Bass Monster, V-Shape, Warm & Smooth, Clarity, Vocals / Podcast, Gaming (Footsteps), Movies, Hip-Hop / EDM, Rock, Late Night, Laptop Speakers and Flat.
- ðŸ”Š **Per-device profiles**: Bluetooth headphones, wired headphones and laptop speakers each keep their own sound.
- ðŸ›¡ï¸ **Distortion protection**: the app sets the preamp automatically so bass boosts don't clip or crackle. A **Volume** knob lets you take loudness back when you want it.
- ðŸ’¾ **Save your own profiles**, plus an on/off switch for instant A/B comparison.
- âš¡ **Instant**: changes apply live with no restart and no lag. It's lightweight (pure Python, no extra packages) and can start with Windows.

## ðŸš€ Install

1. **Install [Equalizer APO](https://sourceforge.net/projects/equalizerapo/files/latest/download)** (free). When the *Device Selector* opens, tick your **headphones / speakers**. **Don't tick** any "Headset â€¦ Hands-Free" device (see the [FAQ](#-my-bluetooth-headphones-have-no-sound-when-the-microphone-is-on)). Then reboot.
2. **Install [Python 3.10+](https://www.python.org/downloads/windows/)**, if you don't already have it.
3. **Download this repo** (green **Code** button â†’ *Download ZIP*), unzip it, and double-click **`install.bat`**. It creates a desktop shortcut and, optionally, starts Headphone EQ with Windows.

Or run it directly:

```bat
pythonw headphone_eq.pyw
```

## ðŸŽšï¸ Which profile should I use?

| Your problem | Try |
|---|---|
| Headphones sound thin / cheap / no bass | **Headphone Fix**, then add **Bass** to taste |
| Want much more bass | **Bass Boost** â†’ **Bass Monster** â†’ **Hip-Hop / EDM** |
| Sound is harsh, shrill or fatiguing | **Warm & Smooth**, or turn **Treble** down |
| Sound is muffled or dull | **Clarity**, or turn **Clarity** / **Treble** up |
| Voices hard to understand (podcasts, calls, YouTube) | **Vocals / Podcast** |
| Hearing footsteps in games (Valorant, CS2, Fortnite, PUBG) | **Gaming (Footsteps)** |
| Laptop speakers sound tinny | **Laptop Speakers** |
| Listening quietly at night | **Late Night** |

## â“ FAQ

### How do I boost bass on Windows 11 / Windows 10?
Windows has no built-in equalizer, and "Bass Boost" under *Sound â†’ Enhancements* is missing on most PCs. Install Equalizer APO and Headphone EQ, then turn the **Bass** knob up or pick the **Bass Boost** profile. It works with any headphones, earbuds, speakers, USB DAC or Bluetooth device.

### Why do my headphones sound bad / lack bass?
Most budget headphones and earbuds are tuned bright and thin, and a loose fit leaks bass. An EQ restores what's missing. The **Headphone Fix** profile is a gentle "Harman-style" correction: more sub-bass, less mud, and a bit more presence.

### ðŸ”‡ My Bluetooth headphones have no sound when the microphone is on
When an app opens the mic, Bluetooth headphones switch from stereo mode (A2DP) to **Hands-Free / Headset mode (HFP)**. Two things commonly break here:

1. **Equalizer APO is installed on the "Hands-Free" device.** That often makes calls completely silent. Open the Device Selector (**+** button in the app) and **untick every "Headset â€¦ Hands-Free" device**.
2. **The call goes to the wrong device.** In *Sound settings â†’ More sound settings*, right-click **Headset (â€¦ Hands-Free)** â†’ **Set as Default Communication Device**. In Discord / Teams / Zoom / WhatsApp, set *Output* to that same device, or to "Default communication device".

### The Equalizer APO Device Selector says "no Qt platform plugin could be initialized"
Use the **+** button in Headphone EQ. It launches the Device Selector with the right plugin path. Or run, as administrator:
```bat
set QT_PLUGIN_PATH=C:\Program Files\EqualizerAPO\qt && "C:\Program Files\EqualizerAPO\DeviceSelector.exe"
```

### The sound got quieter after I added bass
That's on purpose: boosting bass by 10 dB would otherwise clip and crackle, so the app lowers the overall level to compensate. Turn up the **Volume** knob (or Windows volume). If very bassy songs start to crackle, turn it back down a little.

### Does it work with laptop speakers?
Yes. Add them with the **+** button, then pick the **Laptop Speakers** profile. It cuts the deep sub-bass that tiny speakers can't play (boosting it only causes rattling) and lifts the upper bass you *can* hear, so the speakers sound fuller and louder.

### Does it affect microphone / call quality?
No. Headphone EQ only changes playback, never your microphone.

## ðŸ› ï¸ How it works

Headphone EQ writes `C:\Program Files\EqualizerAPO\config\config.txt`, which Equalizer APO reloads instantly. Each device gets a `Device:` section containing a `Preamp`, a 10-band `GraphicEQ` and the tone-knob filters: low shelf at 105 Hz, peaking at 900 Hz and 3.2 kHz, high shelf at 7 kHz. The curve in the app is computed with the same RBJ biquad maths APO uses. Before the first write, the app backs up your original `config.txt` as `config.txt.bak-before-headphone-eq`. Settings are stored in `%APPDATA%\HeadphoneEQ\settings.json`.

## ðŸ¤ Contributing

Issues and pull requests are welcome, especially **new presets for specific headphone models** (Sony, JBL, Boat, Soundcore, AirPods, Galaxy Buds, HyperX, Logitech, etc.).

## ðŸ“„ License

[MIT](LICENSE). Free for personal and commercial use. Headphone EQ isn't affiliated with Equalizer APO, which is licensed separately (GPL-2.0).

---

<sub>Search terms: headphone equalizer windows 11, headphone fix, bass booster for pc, windows 10 equalizer, system wide equalizer, equalizer apo gui, equalizer apo alternative interface, peace equalizer alternative, fxsound alternative, boom 3d alternative free, headphones no bass fix, earbuds sound bad fix, bluetooth headphones sound bad windows, bluetooth headset no sound when mic on, improve headphone sound quality pc, laptop speaker equalizer, audio enhancer windows, free eq app windows, bass and treble control windows 11, sound equalizer for gaming footsteps.</sub>
