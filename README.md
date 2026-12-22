# AI Writing Office

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Văn phòng AI phục vụ báo chí, nghiên cứu và soạn thảo. **Production:** https://ai-writing-office.vercel.app/

## Nguồn chuẩn và phạm vi

- `main` là nhánh chuẩn cho phát triển mới sau khi đồng bộ với Production và dọn lịch sử khỏi cây làm việc.
- Production được triển khai từ `main`; xem Vercel để lấy commit đang phục vụ chính xác.
- `web/vercel-office/`: duy nhất một gốc triển khai web, gồm API Python và tài nguyên public được kiểm tra checksum.
- `desktop/`: Windows Tauri 2, tìm kiếm thư mục cục bộ và Evidence Pack; bộ cài có tại [Download](https://ai-writing-office.vercel.app/downloads.html).
- `backend/cloudflare/`: Worker, D1 schema, migration và kiểm thử; không chạy migration tự động.
- `services/ai/`, `services/local_engine/`: AI router, workflow và local engine.
- `web/studio-natural/`, `web/studio-compact/`, `web/galaxy-theme/`, `scripts/blender/`, `scripts/characters/`, `data/characters/`: nguồn dựng, công cụ chỉnh sửa và kiểm thử 3D/UI; không phải website hoặc deployment riêng.
- `docs/hybrid/`: tài liệu hiện trạng, release gates và lịch sử.

## Môi trường phát triển trên đám mây

[GitHub Codespaces](.devcontainer/README.md): Python 3.12, Node.js 24, preview riêng tư và smoke test không gọi dịch vụ thật.

## Build và kiểm tra

Từ checkout sạch:

```sh
python web/vercel-office/build_ui.py
python scripts/recover_production_ui.py --verify
python scripts/prepare_offline_preview.py --output build/offline-office
npm ci --ignore-scripts
npm test
```

Vercel: root `web/vercel-office`, build `python build_ui.py`, output `public`. Build không tải tài nguyên từ Production. Khi chỉnh sửa public assets, cập nhật manifest có chủ đích bằng `python scripts/update_asset_manifest.py` sau khi stage các file mới; không tự tạo lại manifest trong build.

Desktop: xem [desktop/README.md](desktop/README.md). CI hiện hành: Local engine and AI safety, Hybrid source recovery, Windows Desktop Preview (publisher chỉ nhận Windows từ main). Download chỉ cung cấp một bộ cài được pin trong web/vercel-office/desktop-release.json. Lịch sử các workflow/preview cũ vẫn nằm trong Git.

## Bảo mật và giới hạn

Không commit API key, token, dữ liệu cá nhân, kết quả nghiên cứu riêng tư hoặc thông tin phiên đăng nhập. AI thật vẫn cần tài khoản, nhà cung cấp và cấu hình miễn phí được phê duyệt; hiện chưa có bằng chứng nghiệm thu toàn bộ 12 Agent. Build không chứng minh hoạt động đăng nhập Google hay cài đặt Windows trên máy sạch.

[Trạng thái hiện tại](docs/hybrid/PROJECT_STATUS.md) · [Triển khai](docs/hybrid/DEPLOYMENT.md) · [Dọn repository và khôi phục](docs/hybrid/REPOSITORY_CLEANUP.md)

## Bảo trì và hiệu năng

Xem [bản đồ mã nguồn và quy tắc build](docs/hybrid/MAINTENANCE.md). `npm run build:3d` chỉ tạo bản authoring trong `build/authoring/`, không tự ghi đè bundle Production đã pin.

Xem thêm [Clean Architecture — 2026-12-07](docs/hybrid/CLEAN_ARCHITECTURE.md) để phân biệt mã vận hành, công cụ authoring, tài liệu lịch sử và các điều kiện loại bỏ phụ thuộc.

## Bản đồ mã nguồn tự cập nhật cho Agent

Đọc [AGENTS.md](AGENTS.md) và [Graphify agent workflow](docs/hybrid/GRAPHIFY.md) trước khi thêm tính năng hoặc sửa lỗi. [GitHub Actions](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/workflows/graphify-context.yml) tự tạo đồ thị code-only cho commit/PR mới, không gọi AI hay thay đổi Production.

## License / Giấy phép

Original project software and associated documentation for which the maintainer holds licensing rights are licensed under the [MIT License](LICENSE). Third-party code, dependencies, models, fonts, datasets and other assets remain subject to their respective licenses and attribution requirements; the MIT grant does not relicense them or grant rights the maintainer does not hold.

- MakeHuman-derived assets: [asset attribution and CC0 notices](web/vercel-office/public/ATTRIBUTION.md).
- Open Sans font: [original font license](web/vercel-office/public/fonts/LICENSE-Open-Sans.txt).
- OCR trained data: [Apache 2.0 license](web/vercel-office/ocr-data/LICENSE).

The license does not grant access to the hosted private workspace, credentials, API keys, user data or private research materials. Dependencies and other third-party material must be used in accordance with their own terms.
