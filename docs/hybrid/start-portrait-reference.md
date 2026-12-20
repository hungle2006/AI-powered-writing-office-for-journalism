# Lumen reference motion — Start
The user supplied a 4K, ~4-second video as the visual reference for the second Start scene:
`https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260601_110537_3a579fa0-7bbc-4d94-9d25-0e816c7840f5.mp4`.
The reference is not played or displayed in the website. Sixteen cropped poses are used as a color and silhouette lookup by an original particle renderer; the website retains AI Writing Office copy and navigation. The atlas is local and contains transparent background, not the entire source video or its interface.
- Frame preparation: decode at 4 frames/s, scale to 1400×788, crop (600,48)–(1340,788), resize to 384×384; derive foreground via dark minimum RGB and chromatic saturation, keep largest connected component, close three pixels, fill interior reflective holes; preserve the bottom crop. Pack 16 RGBA tiles in a 4×4 WebP.
- The per-frame table stores 512 area-quantile rows: left, right, y, 1 as normalized unsigned 16-bit data. Vertex IDs use deterministic random quantiles; neighboring poses interpolate both coordinates and source color. No raster video layer is displayed.
- Desktop motion: previous/current X delta × 0.8 / width, clamped; smoothed, reversible. Under 1024px the timeline advances automatically while visible, finishing each turn before reversing. Reduced motion uses the particle-rendered neutral poster. CPU canvas can sample the same atlas when WebGL is unavailable.
- The first-scene unified Genesis stream and existing EVA exit retain their original particle identity and adaptive quality tiers. The reference is a 2.5D pose sequence rather than a fully reconstructed 3D model; it cannot supply viewpoints not present in the video.
- Inter Regular is self-hosted under the SIL Open Font License, distributed beside the subset in public/fonts/inter-lumen-OFL.txt.
- Free Only: no AI/provider request, paid service, new frontend dependency or runtime external video/font connection.
