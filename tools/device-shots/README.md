# Rackside device images

Images of Rackside running on iPhone, Apple Watch and Apple TV for `/rackside/`.

## Apple's rules (App Store Marketing Guidelines)

- Use **Apple-provided product bezels** only. No drawn, 3D or look-alike Apple devices.
- Show the app **as it appears when running**, on the latest OS. No blank screens, no Home Screen
  (widgets are the exception, with no third-party apps visible), no TV manufacturer names.
- Use fictional data, not a real person's.
- Show devices upright, unmodified, at their correct relative scale, and at least 200 px tall on screen.

## Steps

1. Download the bezels (accept Apple's license) from
   https://developer.apple.com/design/resources/#product-bezels: the newest iPhone Pro,
   Apple Watch and Apple TV (Apple TV is shown on a generic TV). Put the PNGs in `bezels/`
   (git-ignored, because Apple's license doesn't let us redistribute them).
2. Capture screenshots (the same ones as the App Store listing): Today on iPhone, the
   whiteboard on Apple TV, set logging on the Watch.
3. Compose, then commit only the results:

   ```sh
   pip install pillow
   python3 tools/device-shots/compose.py bezels/iphone.png shots/today.png assets/rackside/devices/iphone.webp
   python3 tools/device-shots/compose.py bezels/tv.png shots/whiteboard.png assets/rackside/devices/tv.webp
   python3 tools/device-shots/compose.py bezels/watch.png shots/watch-set.png assets/rackside/devices/watch.webp
   ```

   Before screenshots exist, the iPhone and TV can show the app's real launch screen:
   `python3 tools/device-shots/compose.py bezels/iphone.png --launch iphone assets/rackside/devices/iphone.webp`

4. Paste this section into `rackside/index.html` right after `</header>`:

   ```html
   <section class="max-w-5xl mx-auto px-6 pb-12" aria-label="Rackside on iPhone, Apple Watch and Apple TV">
       <div class="flex items-end justify-center gap-6 md:gap-10">
           <img src="/assets/rackside/devices/iphone.webp" alt="Rackside on iPhone: today's workout" class="h-72 md:h-[26rem] w-auto">
           <img src="/assets/rackside/devices/tv.webp" alt="Rackside whiteboard on Apple TV" class="hidden sm:block h-56 md:h-80 w-auto">
           <img src="/assets/rackside/devices/watch.webp" alt="Rackside on Apple Watch: logging a set" class="h-28 md:h-36 w-auto">
       </div>
   </section>
   ```

   Keep the heights proportional to the real devices (Apple's relative-scale rule); adjust after
   seeing the actual bezel sizes.
