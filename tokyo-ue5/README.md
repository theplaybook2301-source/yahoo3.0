# TokyoTrip: đi bộ du lịch Shibuya (Unreal Engine 5.7, góc nhìn thứ nhất)

Bạn là một du khách vừa đến Tokyo. Bạn đứng cạnh tượng Hachikō, trong ví có ¥20.000 tiền mặt và một thẻ ngân hàng.
Bản đồ là khu Shibuya thật, khoảng 1,4 × 1,4 km quanh giao lộ Scramble, dựng từ dữ liệu OpenStreetMap.
Ngôi nhà nào cũng có cửa để vào. Trong nhà có konbini, quán ramen và sushi, quán cà phê, izakaya, phòng karaoke, cửa hàng
lưu niệm, ngân hàng, đền thần đạo, nhà ga, văn phòng và căn hộ chiếu tatami.

Không có NPC, không có thương hiệu hay logo thật. Biển hiệu là các mảng màu phát sáng về đêm.

## Trong thư mục này

```
README.md                  file này
Data/shibuya_osm.json.gz   dữ liệu OSM thô đã tải (© OpenStreetMap contributors, ODbL)
Tools/
  fetch_osm.py             tải dữ liệu OSM (Overpass, nếu lỗi thì dùng API chính của OSM)
  build_tiles.py           dựng 36 ô bản đồ .glb và file thế giới shibuya_world.json
  check_mesh.py            kiểm tra các ô .glb và file JSON (thêm --khronos: chạy gltf-validator chính thức)
  requirements.txt         numpy, shapely
Unreal/TokyoTrip/
  TokyoTrip.uproject       dự án UE 5.7 (C++)
  Config/                  cấu hình đồ họa cho RTX 3070 Ti, TSR 67%, texture pool 3 GB
  Source/TokyoTrip/        11 class C++ chính (xem bên dưới)
  Content/Python/tokyo_import.py   script chạy trong Editor: tạo vật liệu, nhập bản đồ, dựng level
  Content/MapData/shibuya_world.json   cửa, đèn đường, máy bán nước, hòm thư, bãi đỗ xe, điểm đóng dấu
  MapData/Tiles/T_xx_yy.glb  36 ô bản đồ (250 × 250 m mỗi ô)
```

## Cần có

- Windows 10/11, **Unreal Engine 5.7** (Epic Games Launcher).
- **Visual Studio 2022** (hoặc chỉ cần *Build Tools for Visual Studio 2022*, không có giao diện soạn code).
  Trong Visual Studio Installer, tick workload "Desktop development with C++" hoặc "Game development with C++"
  (có MSVC và Windows SDK). Ở tab *Individual components*, tick thêm **.NET Framework 4.8.1 SDK** và
  **.NET Framework 4.8.1 targeting pack**. Thiếu hai mục này, Unreal sẽ báo `Could not find NetFxSDK install dir`
  rồi `TokyoTrip could not be compiled`.
- Card đồ họa: cấu hình được chỉnh cho RTX 3070 Ti 8 GB. Card yếu hơn vẫn chạy được nếu tắt ray tracing (xem phần Đồ họa).
- Python 3.10+: chỉ cần khi muốn dựng lại bản đồ. Script trong Unreal dùng Python có sẵn của Editor.

## Cài đặt và chạy lần đầu

1. **Build C++.** Nhấp phải vào `Unreal/TokyoTrip/TokyoTrip.uproject`, chọn *Generate Visual Studio project files*.
   Mở `TokyoTrip.sln`, chọn cấu hình **Development Editor / Win64**, rồi Build.
   (Cách khác: nhấp đúp vào `.uproject` và chọn *Yes* khi được hỏi build module.)
2. **Mở Editor.** Lần đầu Editor sẽ báo không tìm thấy map `/Game/Shibuya`. Đây là chuyện bình thường, vì map sẽ được tạo ở bước 4.
3. **(Nên làm) Thêm xe.** Content Browser → *Add* → *Add Feature or Content Pack* → chọn gói **Vehicle** (Blueprint) → *Add to Project*.
   Script ở bước 4 tự tìm `SKM_SportsCar` và `ABP_SportsCar`. Không có gói này thì game vẫn chạy, chỉ là không có xe.
4. **Dựng bản đồ.** Chọn *Tools* → *Execute Python Script…* → chọn `Content/Python/tokyo_import.py`.
   (Hoặc gõ `py "Content/Python/tokyo_import.py"` trong Output Log, ở chế độ Python.)
   Script làm các việc sau:
   - tạo `MPC_TokyoTime` (Night, Hour) và 12 vật liệu trong `/Game/Tokyo/Materials`;
   - nhập 36 ô `.glb` với Nanite, va chạm kiểu "complex as simple" và UV 32 bit, rồi gắn vật liệu theo tên slot;
   - so khung bao của từng ô với `shibuya_world.json`, tự sửa nếu trục bị đảo khi nhập glTF;
   - tạo level `/Game/Shibuya` với các ô bản đồ, `TokyoCity`, `TokyoDayNight`, `PlayerStart` ở tượng Hachikō, mặt trời,
     SkyAtmosphere, SkyLight, sương mù, mây và Post Process, rồi lưu level.

   Lần đầu mất vài phút để build Nanite và biên dịch shader. Chạy lại script bao nhiêu lần cũng được:
   các actor do script đặt (tag `TokyoImport`) sẽ được xóa rồi đặt lại.
   Tùy chọn: `--reimport` (nhập lại các ô), `--materials-only`, `--no-level`.
5. Bấm **Play**.

## Điều khiển

| Việc | Bàn phím / chuột | Tay cầm |
|---|---|---|
| Đi lại / nhìn | W A S D / chuột | cần trái / cần phải |
| Chạy, nhảy | Shift, Space | bấm cần trái, A |
| Tương tác (mua, mở cửa, vào nhà, lên xe…) | **E** hoặc Enter | X |
| Nhấc đồ vật (ghế, thùng…), ném | chuột trái giữ, chuột phải | RT, LT |
| Đèn pin | F | D-pad lên |
| Chụp ảnh (ẩn HUD) | P | D-pad xuống |
| Túi đồ (ăn, uống, dùng đồ) | Tab hoặc I | Y |
| Nhật ký du lịch và sổ đóng dấu | J | View |
| Trợ giúp | H hoặc F1 | Menu |
| Chọn trong menu | ↑ ↓ hoặc con lăn chuột, E để chọn, Q để thoát | D-pad, X, B |
| Tua nhanh 1 giờ | T | |
| **Lái xe:** ga / phanh-lùi / lái | W / S / A D (hoặc phím mũi tên) | RT / LT / cần trái |
| Phanh tay, đổi camera (trong cabin ↔ sau xe), xuống xe | Space, C, E | B, Y, X |

Xe chạy bên trái đường và ghế lái ở bên phải, như ở Nhật.

## Chơi gì

- **Ví tiền:** quán ăn, cửa hàng lưu niệm, đền và karaoke chỉ nhận tiền mặt (¥). Ở konbini và máy bán nước có thể chạm thẻ IC.
  Thẻ IC mua và nạp ở máy vé nhà ga, dùng để qua cổng soát vé. Hết tiền mặt thì rút bằng thẻ ngân hàng ở ATM
  trong konbini hoặc ngân hàng.
- **Đồ ăn uống:** gần 70 món và đồ dùng, giá theo yên: cơm nắm, bento, ramen theo vé mua ở máy, sushi, cơm bò, matcha latte,
  món izakaya… Mua mang đi thì cất vào túi, ăn tại quán thì ăn luôn.
- **Máy bán nước** (202 máy trên phố), **hòm thư đỏ** để gửi bưu thiếp, **ATM**.
- **Đền:** rửa tay ở temizuya, thả tiền và cầu nguyện đúng nghi thức (2 cúi – 2 vỗ – 1 cúi), rút quẻ omikuji.
- **Karaoke:** chọn bài, hát theo nhịp. Có lời và tiếng nhạc tự tổng hợp.
- **Nhà nhiều tầng có thang máy.** Tầng 1 là cửa hàng hoặc quán. Ở nhà từ 5 tầng trở lên, các tầng trên là văn phòng;
  nhà thấp hơn thì các tầng trên là căn hộ chiếu tatami, nơi bạn có thể ngủ để qua đêm.
- **Sổ đóng dấu (6 con dấu):** giao lộ Scramble, tượng Hachikō, tượng Moyai, cổng phố Center Gai, dốc Dōgenzaka,
  đền Konnō Hachimangū. La bàn trên HUD chỉ đường tới con dấu gần nhất.
- **Nhật ký (17 việc):** băng qua Scramble, mua đồ ở konbini, rút quẻ omikuji, hát karaoke, lái xe một vòng, dạo phố đêm…
- **Ngày và đêm:** mặt trời đi theo đúng quỹ đạo ở Tokyo (vĩ độ 35,66°, giờ JST). Về đêm có 1.233 đèn đường,
  cửa sổ và biển hiệu sáng lên. Chỉ khoảng 48 đèn gần bạn nhất là đèn thật, nên game vẫn nhẹ.
- Tiến trình được tự lưu.

## Dựng lại bản đồ (tùy chọn)

```bash
cd Tools
pip install -r requirements.txt
python fetch_osm.py                 # tải lại OSM -> ../Data/shibuya_osm.json.gz (có thể bỏ qua: file đã có sẵn)
python build_tiles.py               # -> Unreal/TokyoTrip/MapData/Tiles/*.glb + Content/MapData/shibuya_world.json
python check_mesh.py                # thêm --khronos nếu đã cài: npm install gltf-validator (trong thư mục Tools)
```

Sau đó chạy lại `tokyo_import.py --reimport` trong Editor.
Muốn làm khu khác thì dùng `fetch_osm.py --lat … --lon … --size …`. Các con dấu đang gắn với địa danh của Shibuya.

Cách dựng:
- Nhà là các khối đùn lên theo chiều cao OSM (`height`, `building:levels`). Không có số liệu thì chiều cao được đặt theo loại nhà.
- Mỗi nhà có một cửa ở bức tường nhìn ra đường gần nhất.
- Vỉa hè cao 15 cm, có bó vỉa ở mép lòng đường. Đường ô tô, bãi đỗ xe và phố đi bộ nằm ở cao độ 0.
- Có vạch sang đường và vạch giữa đường. Cầu cạn và đường ray trên cao có trụ đỡ, lan can và dốc lên xuống.
- Hệ trục: X = đông, Y = nam, Z = lên (cm). Gốc tọa độ là 35,6595 N, 139,7005 E.

## Số liệu thực tế so với kế hoạch

| | Kế hoạch | Bản này |
|---|---|---|
| Vùng chơi | 1,1 × 1,1 km | 1,1 km lõi + 150 m vành ngoài (tường vô hình ở ±700 m) |
| Nhà | ~1.801 | 3.674 trong vùng dữ liệu (2.012 trong vùng lõi) |
| Cửa vào nhà | ~1.783 | 1.966 |
| Ô bản đồ | 35 | 36 (lưới 6 × 6, mỗi ô 250 m) |
| Tam giác | ~86k | ~146k (nhiều hơn do có cầu cạn, bó vỉa và vạch kẻ đường) |
| Đèn đường | ~910 | 1.233 |
| Chỗ đỗ xe | 42 | 86 (trong 61 bãi đỗ ngoài trời) |
| Loại nội thất | 11 | 11 |

Các con số lệch vì dữ liệu OSM hiện tại chi tiết hơn lúc lập kế hoạch.

## C++ (Source/TokyoTrip)

| Class | Vai trò |
|---|---|
| `ATokyoGameMode` | chọn pawn, controller và HUD; tạo City và DayNight nếu level chưa có |
| `ATokyoPlayerController` | ví, menu mua bán, thang máy, vào/ra nhà, lên/xuống xe, karaoke, lưu game |
| `ATokyoCharacter` | đi bộ góc nhìn thứ nhất, đèn pin, nhấc và ném đồ vật, chụp ảnh. Input Enhanced tạo hoàn toàn trong code |
| `ATokyoCar` | xe Chaos Vehicles, camera trong cabin (ghế phải) và camera sau xe |
| `ATokyoCity` | đọc `shibuya_world.json`: cửa (ISM), đèn đường, máy bán nước, hòm thư, con dấu, tượng Hachikō và Moyai, cổng Center Gai, xe đỗ, tường biên |
| `ATokyoInterior` | dựng nội thất từ khối cơ bản, đặt 1 km dưới mặt đường; 11 loại phòng |
| `ATokyoDayNight` | quỹ đạo mặt trời thật của Tokyo, đèn trăng, cập nhật `MPC_TokyoTime` |
| `ATokyoHUD` | HUD vẽ bằng Canvas với font Roboto có dấu tiếng Việt; luôn hiện dòng ghi công OpenStreetMap |
| `UTravelComponent` | tiền, túi đồ, con dấu, nhật ký |
| `UTokyoSaveGame` | dữ liệu lưu |
| `ITokyoUsable` | giao diện chung cho mọi vật có thể bấm E |

Thêm vào đó: `TokyoData` (thực đơn, giá, lời karaoke, nhật ký) và 2 class bánh xe.

## Đồ họa và hiệu năng

`Config/DefaultEngine.ini` đã bật sẵn Lumen, ray tracing phần cứng, Virtual Shadow Maps, Nanite, TSR với độ phân giải
render 67% và texture pool 3 GB.

- **Thiếu FPS:** sửa `r.RayTracing=False` và `r.Lumen.HardwareRayTracing=False`. Lumen vẫn chạy bằng phần mềm.
- **Muốn nét hơn:** tăng `r.ScreenPercentage` lên 75–100.
- **Chỉnh độ sáng ban đêm:** mở `M_TokyoFacade` và sửa các tham số `WindowGlow`, `ShopGlow`, `SignGlow`, `LitFraction`.
  Cũng có thể tạo Material Instance từ vật liệu này.

## Giới hạn và rủi ro, nói thẳng

- **Mã C++ chưa được biên dịch.** Bộ mã này được viết trong môi trường không có Unreal Engine.
  Tôi đã rà soát kỹ, nhưng lần build đầu có thể vẫn cần sửa vài lỗi nhỏ, ví dụ thiếu `#include` hoặc tên hàm đổi giữa các bản 5.x.
  Nếu gặp lỗi, Output/Error List của Visual Studio sẽ chỉ đúng dòng cần sửa.
- **`tokyo_import.py` cũng chưa được chạy trong Editor thật.** Tên thuộc tính Python có thể khác đôi chút giữa các bản 5.x.
  Script bọc các chỗ dễ đổi bằng `try` và ghi cảnh báo vào Output Log, thay vì dừng hẳn.
  Mã HLSL của 12 vật liệu đã được biên dịch thử bằng trình biên dịch HLSL, nhưng chưa qua trình biên dịch vật liệu của Unreal.
- **Phần đã được kiểm tra thật:**
  - dữ liệu OSM đã tải về;
  - 36 ô `.glb` qua được `check_mesh.py` và gltf-validator của Khronos, 0 lỗi, 0 cảnh báo;
  - ảnh xem thử bằng three.js cho thấy nhà, đường, bó vỉa, cầu cạn, cửa và đèn nằm đúng chỗ.
- Mặt đất phẳng vì chưa có dữ liệu cao độ. Dốc Dōgenzaka ngoài đời là dốc thật, trong game thì bằng phẳng.
- Chưa có cây xanh, chưa có NPC và xe chạy tự động (đúng theo kế hoạch).
- Chiều cao và công năng của nhà là ước lượng khi OSM thiếu thông tin.
- Vào nhà là dịch chuyển tới phòng nội thất bên dưới bản đồ. Cửa sổ nhìn từ trong nhà ra là ánh sáng giả, không thấy phố thật.

## Bản quyền dữ liệu

Dữ liệu bản đồ © **OpenStreetMap contributors**, cấp phép **ODbL 1.0** (https://www.openstreetmap.org/copyright).
Dòng ghi công này luôn hiện ở góc màn hình trong game, kể cả khi ẩn HUD để chụp ảnh. Đừng xóa nó.

Nếu bạn phát hành công khai `shibuya_world.json` hoặc các ô `.glb`, đó là cơ sở dữ liệu phái sinh từ OSM và phải đi kèm
giấy phép ODbL. Bản thân game là "tác phẩm tạo ra từ dữ liệu" (Produced Work), chỉ cần giữ dòng ghi công.
