# Editorial contrast backgrounds — 2026-12-04

Baseline: 3be2534b28a1010a8b9038f853c338aa5f6adfef. All 8 HTML pages share public/editorial-palette.css. No JS runtime, API, authentication, desktop pin, 3D mesh, texture or renderer changes. Color only stationary surfaces; neutral inputs, paper and semantic states remain untouched. The old animated full-viewport aurora pseudo-elements are disabled; static gradients use no images, JS, animation or extra blur. Mobile body background uses one gradient. Palette chosen: navy #10182A, lavender #BEAAFF, coral #FF9B7E, teal #70E1DC, blue #8CBAFF, lime #D1ED8C (existing semantic accent). New CSS is the single place to maintain these accents. Browser tests check computed gradients and horizontal overflow in desktop/mobile fixtures; not a visual screenshot acceptance test or physical GPU benchmark. Authenticated panels are not live account tested.

## Office scene background follow-up

The transparent WebGL canvas retains its original lighting, camera, meshes and renderer. Static violet and teal edge glows and a brighter slate-blue center are painted behind it, with a darker night variant and two-layer mobile variant. No added runtime JS, texture, shader, animation or blur. The real WebGL smoke test asserts day/night CSS and returns to day before testing render suspension.
