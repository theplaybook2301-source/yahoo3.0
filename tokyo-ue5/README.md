# TokyoTrip: đi bộ du lịch Shibuya (Unreal Engine 5.8, góc nhìn thứ nhất)

Bạn là một du khách vừa đến Tokyo. Bạn đứng cạnh tượng Hachikō, trong ví có ¥20.000 tiền mặt và một thẻ ngân hàng.
Bản đồ là khu Shibuya thật, khoảng 1,4 × 1,4 km quanh giao lộ Scramble, dựng từ dữ liệu OpenStreetMap.
Ngôi nhà nào cũng có cửa để vào. Trong nhà có konbini, quán ramen và sushi, quán cà phê, izakaya, phòng karaoke, cửa hàng
lưu niệm, ngân hàng, đền thần đạo, nhà ga, văn phòng và căn hộ chiếu tatami.

Không có NPC, không có thương hiệu hay logo thật. Chữ trên biển hiệu và màn hình là chữ Nhật chung chung, tên hiệu hư cấu.

**Đồ họa (bản Photorealism V1.0):** game mở màn ban ngày, 10:30 một ngày giữa hè (19/7: nắng gắt, bóng ngắn và đậm), giống ảnh chụp Shibuya thật. Phím **N** đổi sang
chiều vàng, giờ xanh (chạng vạng) và đêm. Cả bầu trời chỉ do **một** đèn mặt trời chiếu (ban đêm đèn đó thành mặt trăng).
Mặt tiền có **chi tiết hình học thật**: khung cửa sổ, nẹp đố kính, máy lạnh, ống nước, chụp thông gió, mái hiên shop, mái
che lối vào (157.289 chi tiết, vẽ bằng instancing). 17 màn hình LED lớn đổi hình và hắt màu xuống mặt đường.
Hàng cây keyaki, ginkgo và phong, xe buýt đỗ bật đèn, sương mù thể tích quanh đèn. Phím **G** chọn 5 mức chất lượng.
Chi tiết bản nâng cấp: [`docs/NANG_CAP_DO_HOA_V1.md`](docs/NANG_CAP_DO_HOA_V1.md).

**Phố Center Gai (渋谷センター街)** được dựng lại theo ảnh chụp thật, đoạn 258 m từ giao lộ Scramble:
- mặt phố phẳng từ tường sang tường: giữa lát gạch xương cá, viền đá trắng, hai bên lát gạch xám;
- cổng vòm hai tay cong ở đầu phố;
- 13 cột đèn chùm bóng cầu;
- biển dọc dày đặc, nắp rãnh, dây điện;
- tầng trệt là 102 ô cửa hàng kính có nội thất, cửa cuốn, bảng tên, mái bạt, bảng A, cờ; 98 cửa hàng đi vào được (phím **E**);
- tòa sách bên trái lối vào (tên hư cấu), 8 cột điện bê tông có biến áp và dây võng, biển báo, cột chắn, bản đồ khu phố;
- 18 điểm xem thông tin (nhìn vào biển, nhấn **E**).

Ảnh thật đặt cạnh ảnh trước/sau, số đo và việc cần làm trong Editor có trong
[`docs/CENTER_GAI.md`](docs/CENTER_GAI.md).
Mặt đường, vỉa hè, bê tông, tường, cỏ và vỏ cây dùng **texture quét từ ảnh chụp vật liệu thật** (Poly Haven, CC0),
đúng kích thước ngoài đời. Các thứ riêng của Tokyo (biển hiệu, màn hình LED, gạch dẫn đường, nắp cống, lá cây) và mô hình
thì sinh bằng code. Mọi thứ đã có sẵn trong thư mục, không cần tải thêm.

## Trong thư mục này

```
README.md                  file này
CAP_NHAT_VA_CHAY.bat       cài / cập nhật game một chạm trên Windows rồi mở Unreal Editor (xem mục "Cài một chạm")
Data/shibuya_osm.json.gz   dữ liệu OSM thô đã tải (© OpenStreetMap contributors, ODbL)
Tools/
  fetch_osm.py             tải dữ liệu OSM (Overpass, nếu lỗi thì dùng API chính của OSM)
  make_textures.py         sinh 41 texture PBR bằng code (nhựa đường, gạch lát, bê tông, tường, vỏ cây, lá,
                           nắp cống, gạch dẫn đường, biển hiệu, biển phố Center Gai, 16 khung hình màn hình LED)
                           + atlas.json
  fetch_scans.py           tải 9 bộ texture quét từ ảnh thật (Poly Haven, CC0) và đóng gói thay cho bản sinh bằng code
  make_props.py            sinh mô hình cây (keyaki, ginkgo, phong; tán tròn nhiều khối, AO trong tán), xe buýt,
                           ống mưa và 12 mô-đun mặt tiền (.glb)
  make_city_props.py       sinh 12 đồ vật phố bo tròn (.glb): cột đèn, máy bán nước, hòm thư, đèn lồng, torii, cửa kính,
                           hộp đèn biển hiệu, bàn đóng dấu, 2 tượng, áp phích giấy, rèm noren
  make_posters.py          vẽ atlas 8 áp phích giấy dán tường T_Posters_C.png (font OFL, không thương hiệu thật)
  build_tiles.py           dựng 36 ô bản đồ .glb, file thế giới shibuya_world.json và vị trí chi tiết mặt tiền
  facade_details.py        đặt khung cửa sổ, nẹp đố kính, máy lạnh, ống, chụp gió, mái hiên theo đúng lưới cửa sổ của shader
  center_gai.py            phố Center Gai theo ảnh thật: mặt lát 3 dải, cổng vòm, cột đèn, biển hiệu, nắp rãnh, dây điện
  center_gai_shops.py      Center Gai: ô cửa hàng tầng trệt (kính, nội thất, cửa cuốn, bảng tên, đồ bày), cửa đi vào được
  center_gai_infra.py      Center Gai: cột điện, dây, biển báo, cột chắn, bản đồ khu phố, biển nhà sách, điểm xem thông tin
  cg_shop_art.py           atlas T_CGShop_C/E (nội thất, kệ, cờ, bảng A, biển báo, bản đồ khu phố), gọi từ make_textures.py
  fetch_fonts.py           (tùy chọn) tải font tiếng Nhật giấy phép OFL để vẽ chữ biển hiệu; font không commit, không vào game
  street_props.py          đồ vật phố gắn vào các ô: biển hiệu, màn hình LED, cột điện, dây điện, đèn giao thông,
                           rào chắn, gạch dẫn đường, nắp cống, máy lạnh/bồn nước trên mái, vị trí cây và xe buýt
  check_mesh.py            kiểm tra các ô .glb và file JSON (thêm --khronos: chạy gltf-validator chính thức)
  win/cap_nhat.ps1         phần việc của CAP_NHAT_VA_CHAY.bat: tìm Unreal 5.8, build C++, nhập dữ liệu khi đổi, mở Editor
  check_walk.py            kiểm tra đi lại ở Center Gai trên tam giác va chạm: cửa hàng, điểm thông tin, thông suốt dọc phố
  requirements.txt         numpy, shapely, Pillow
Unreal/TokyoTrip/
  TokyoTrip.uproject       dự án UE 5.7 (C++)
  Config/                  cấu hình đồ họa: Lumen, VSM, Nanite, TSR; 5 mức chất lượng trong DefaultScalability.ini
  Source/TokyoTrip/        13 class C++ chính và module TokyoGraphics (xem bên dưới)
  Content/Python/tokyo_import.py   script chạy trong Editor: nhập texture, tạo 36 vật liệu PBR, nhập bản đồ và đồ vật, dựng level
  Content/MapData/shibuya_world.json   cửa, đèn đường, máy bán nước, hòm thư, bãi đỗ xe, điểm đóng dấu, cây, xe buýt, màn hình,
                           điểm xem thông tin, áp phích dán tường
  Content/MapData/shibuya_facade.json + .bin   157.289 chi tiết mặt tiền (vị trí, hướng, kích thước, loại)
  MapData/Tiles/T_xx_yy.glb  36 ô bản đồ (250 × 250 m mỗi ô)
  MapData/Textures/        texture: bản quét thật (fetch_scans.py, nguồn ghi trong sources.json) + bản sinh bằng code
  MapData/Props/           cây, xe buýt, ống mưa (make_props.py) và 12 đồ vật phố City_*.glb (make_city_props.py)
  MapData/Facade/          12 mô-đun mặt tiền do make_props.py sinh ra
docs/
  KIEM_TRA_DO_HOA.md       Giai đoạn 1: kiểm tra đồ họa trước khi nâng cấp
  NANG_CAP_DO_HOA_V1.md    Giai đoạn 2–7: từng file đã sửa, việc cần làm trong Editor, số liệu, ảnh trước/sau
  CENTER_GAI.md            phố Center Gai dựng theo ảnh thật: nguồn ảnh, số đo, hiệu chỉnh màu, ảnh so sánh, việc cần làm
  THANH_PHO_LUNG_LINH.md   đồ vật bo tròn, tán cây tròn, pha màu, vật liệu như ngoài đời, áp phích giấy và rèm vải bay
                           theo gió: kiểm chứng, việc cần làm, ảnh trước/sau
```

## Cần có

- Windows 10/11, **Unreal Engine 5.8** (Epic Games Launcher hoặc bản tự build).
- **Visual Studio 2022** (hoặc chỉ cần *Build Tools for Visual Studio 2022*, không có giao diện soạn code).
  Trong Visual Studio Installer, tick workload "Desktop development with C++" hoặc "Game development with C++"
  (có MSVC và Windows SDK). Ở tab *Individual components*, tick thêm **.NET Framework 4.8.1 SDK** và
  **.NET Framework 4.8.1 targeting pack**. Thiếu hai mục này, Unreal sẽ báo `Could not find NetFxSDK install dir`
  rồi `TokyoTrip could not be compiled`.
- Card đồ họa: lần đầu chạy bản game, Unreal tự đo phần cứng để chọn mức chất lượng; đổi bằng phím G (xem phần Đồ họa).
- Python 3.10+: chỉ cần khi muốn dựng lại bản đồ. Script trong Unreal dùng Python có sẵn của Editor.

## Cài một chạm và cập nhật (Windows, khuyên dùng)

File `CAP_NHAT_VA_CHAY.bat` làm hết các bước. Lần đầu nó tải toàn bộ game về máy. Các lần sau nó cập nhật đè lên bản
mới nhất rồi mở Unreal Editor. Bạn chỉ cần bấm **Play**.

Cần có sẵn: Unreal Engine 5.8, Visual Studio 2022 (xem mục *Cần có* bên dưới) và **Git**.
Chưa có Git thì mở Command Prompt, gõ `winget install --id Git.Git -e`, rồi mở lại Command Prompt.

**Lần đầu.** Mở Command Prompt, dán một lệnh để tải file về ổ F (đừng đặt file vào trong `F:\Tokyotrip`):
```
curl -L -o F:\TokyoTrip_CapNhat.bat https://raw.githubusercontent.com/theplaybook2301-source/yahoo3.0/ccr-8eb6d3ae-zn77y2/tokyo-ue5/CAP_NHAT_VA_CHAY.bat
```
Sau đó nhấp đúp vào `F:\TokyoTrip_CapNhat.bat`.

**Các lần sau.** Bấm lối tắt **TokyoTrip - Cap nhat va choi** trên Desktop. File cập nhật tạo lối tắt này ở lần chạy đầu
tiên, trỏ vào `F:\Tokyotrip\tokyo-ue5\CAP_NHAT_VA_CHAY.bat`, nên luôn dùng bản mới nhất. Nhớ đóng Unreal Editor trước.

File làm theo thứ tự:
1. Kiểm tra Unreal Editor đang đóng và máy có Git.
2. Lần đầu: tải game vào `F:\Tokyotrip` (khoảng 250 MB, chỉ bản mới nhất). Lần sau: tải phần thay đổi rồi **ghi đè**
   mọi file của game bằng bản mới. Những file Unreal tự sinh vẫn giữ nguyên: asset đã nhập (`Content/Tokyo`, level
   `Shibuya`), `Binaries`, `Saved`, gói Vehicle nếu bạn đã thêm.
3. Tự tìm Unreal Engine 5.8 (registry của Epic Launcher, rồi các thư mục hay gặp như `F:\UE\UE_5.8`). Không tìm thấy thì
   hỏi đường dẫn một lần và nhớ vào `F:\Tokyotrip\engine_path.txt`.
4. Build C++ (`TokyoTripEditor`, Win64, Development). Lần đầu mất vài phút, các lần sau chỉ dịch phần thay đổi.
5. Nếu dữ liệu bản đồ, texture hoặc `tokyo_import.py` thay đổi (hoặc chưa có level `Shibuya`): mở Unreal và tự chạy
   `tokyo_import.py --reimport`. Cửa sổ đen chờ tới khi script ghi dấu "nhập xong" (`Saved/TokyoImport.ok`).
   Lần đầu lâu, vì Unreal phải biên dịch shader và nhập 36 ô bản đồ. Nếu chỉ C++ thay đổi thì bỏ qua bước này.
6. Mở Unreal Editor với level Shibuya.

Muốn cài vào thư mục khác: sửa dòng `set "DEST=F:\Tokyotrip"` trong file `.bat` đã tải trước khi chạy lần đầu.
Muốn buộc nhập lại dữ liệu:
`powershell -ExecutionPolicy Bypass -File F:\Tokyotrip\tokyo-ue5\Tools\win\cap_nhat.ps1 -Dest F:\Tokyotrip -ForceImport`.

Nếu có lỗi, cửa sổ đen dừng lại và in các dòng lỗi (lỗi build C++, hoặc dòng cuối của `Saved/Logs/TokyoTrip.log` khi
nhập lỗi). Chụp màn hình gửi cho Claude.

Nói thẳng: file này đã được chạy thử với Git thật và PowerShell 7 trên Linux, dùng Unreal giả lập (kiểm tra cài lần
đầu, cập nhật chỉ C++, cập nhật dữ liệu, lỗi build, lỗi nhập, sai phiên bản Unreal). Phần `.bat` và lần chạy thật với
Unreal trên Windows chưa được thử.

## Cài đặt thủ công (nếu không dùng file cập nhật)

1. **Build C++.** Nhấp phải vào `Unreal/TokyoTrip/TokyoTrip.uproject`, chọn *Generate Visual Studio project files*.
   Mở `TokyoTrip.sln`, chọn cấu hình **Development Editor / Win64**, rồi Build.
   (Cách khác: nhấp đúp vào `.uproject` và chọn *Yes* khi được hỏi build module.)
   Khi cập nhật lên bản có class C++ mới (ví dụ `TokyoFacadeDetail`), hãy đóng Editor rồi build. Live Coding không thêm được class mới.
2. **Mở Editor.** Lần đầu Editor sẽ báo không tìm thấy map `/Game/Shibuya`. Đây là chuyện bình thường, vì map sẽ được tạo ở bước 4.
3. **(Nên làm) Thêm xe.** Content Browser → *Add* → *Add Feature or Content Pack* → chọn gói **Vehicle** (Blueprint) → *Add to Project*.
   Script ở bước 4 tự tìm `SKM_SportsCar` và `ABP_SportsCar`. Không có gói này thì game vẫn chạy, chỉ là không có xe.
4. **Dựng bản đồ.** Chọn *Tools* → *Execute Python Script…* → chọn `Content/Python/tokyo_import.py`.
   (Hoặc mở *Window* → *Output Log*, để ô lệnh ở chế độ **Cmd** (mặc định) và gõ `py tokyo_import.py --reimport`.
   Unreal tự tìm file trong `Content/Python`. Đừng chuyển ô lệnh sang chế độ *Python*: ở đó lệnh `py` không chạy.
   Nếu bạn đã dựng bản đồ từ bản cũ, **bắt buộc dùng `--reimport`** để nhập lại các ô có đồ vật phố mới.)
   Script làm các việc sau:
   - nhập 47 texture vào `/Game/Tokyo/Textures` (đúng kiểu sRGB/normal/mask);
   - tạo `MPC_TokyoTime` (Night, Hour, Clock, Wetness, Rain, Season, Wind) và 33 vật liệu PBR trong `/Game/Tokyo/Materials`;
   - nhập 36 ô `.glb` với Nanite, va chạm kiểu "complex as simple" và UV 32 bit, rồi gắn vật liệu theo tên slot;
   - nhập cây, xe buýt, ống mưa vào `/Game/Tokyo/Props` và 12 mô-đun mặt tiền vào `/Game/Tokyo/Facade` (Nanite);
   - so khung bao của từng ô với `shibuya_world.json`, tự sửa nếu trục bị đảo khi nhập glTF;
   - tạo level `/Game/Shibuya` với các ô bản đồ, `TokyoCity`, `TokyoDayNight`, `TokyoStreetDressing` (cây, xe buýt,
     đèn màn hình), `TokyoFacadeDetail` (chi tiết mặt tiền), `PlayerStart` ở tượng Hachikō, một đèn mặt trời 110.000 lux,
     SkyAtmosphere, SkyLight, sương mù thể tích, mây và Post Process, rồi lưu level.

   Lần đầu mất vài phút để build Nanite và biên dịch shader. Chạy lại script bao nhiêu lần cũng được:
   các actor do script đặt (tag `TokyoImport`) sẽ được xóa rồi đặt lại.
   Tùy chọn: `--reimport` (nhập lại các ô), `--materials-only`, `--no-level`, `--stamp` (ghi dấu nhập xong, dùng bởi file cập nhật).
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
| Đổi giờ: ngày → chiều vàng → giờ xanh → đêm | **N** | |
| Chất lượng đồ họa: Thấp → Trung bình → Cao → Rất cao → Điện ảnh | **G** | |
| Đổi thời tiết (quang → nhiều mây → mưa → mưa giông) | **R** | |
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
- **Ngày và đêm:** mặt trời đi theo đúng quỹ đạo ở Tokyo (vĩ độ 35,66°, giờ JST). Game mở màn ban ngày; phím N nhảy tới
  chiều vàng, giờ xanh hoặc đêm.
  Thời gian trôi chậm: 1 giờ trong game bằng 10 phút thật. Về đêm có 1.233 đèn đường, cửa sổ và biển hiệu sáng lên.
  Chỉ khoảng 48 đèn đường gần bạn nhất là đèn thật, nên game vẫn nhẹ.
- **Thời tiết:** bấm R. Khi mưa, đường ướt dần và vũng nước gợn sóng vì hạt mưa.
  Sương dày lên và trời tối hơn, cửa hàng bật đèn sớm. Tạnh mưa thì mặt đường khô dần trong khoảng 15 phút.
- Tiến trình được tự lưu.

## Dựng lại bản đồ (tùy chọn)

Chạy đúng thứ tự này (build_tiles.py đọc `atlas.json` do make_textures.py tạo):

```bash
cd Tools
pip install -r requirements.txt
python fetch_osm.py                 # tải lại OSM -> ../Data/shibuya_osm.json.gz (có thể bỏ qua: file đã có sẵn)
python fetch_fonts.py               # (tùy chọn) font OFL vào Tools/fonts/; make_textures.py tự dùng nếu có
python make_textures.py             # -> MapData/Textures/*.jpg|png + atlas.json (cần font Nhật: IPAGothic, Noto CJK
                                    #    hoặc Meiryo của Windows; chỉ định bằng --font duong/dan/font.ttf).
                                    #    Bỏ qua các bộ đã thay bằng bản quét (ghi trong sources.json).
python fetch_scans.py               # (tùy chọn) tải lại 9 bộ texture quét; --res 4k nếu muốn nét hơn
python make_props.py                # -> MapData/Props/*.glb (cây, xe buýt, ống mưa) + MapData/Facade/*.glb (12 mô-đun)
python build_tiles.py               # -> MapData/Tiles/*.glb + Content/MapData/shibuya_world.json
                                    #    + Content/MapData/shibuya_facade.json/.bin (chi tiết mặt tiền)
python check_mesh.py                # thêm --khronos nếu đã cài: npm install gltf-validator (trong thư mục Tools)
python check_walk.py                # đi lại ở Center Gai (cửa hàng, điểm thông tin); --png để xuất ảnh vùng đi được
```

Sau đó chạy lại `tokyo_import.py --reimport` trong Editor.
Muốn làm khu khác thì dùng `fetch_osm.py --lat … --lon … --size …`. Các con dấu đang gắn với địa danh của Shibuya.

Cách dựng:
- Nhà là các khối đùn lên theo chiều cao OSM (`height`, `building:levels`). Không có số liệu thì chiều cao được đặt theo loại nhà.
- Mỗi nhà có một cửa ở bức tường nhìn ra đường gần nhất.
- Vỉa hè cao 15 cm, có bó vỉa ở mép lòng đường. Đường ô tô, bãi đỗ xe và phố đi bộ nằm ở cao độ 0.
- Phố Center Gai (`center_gai.py`) không có vỉa hè: mặt lát ở cao độ 0 chạy sát chân tường hai bên, như ngoài đời.
- Có vạch sang đường, vạch giữa đường và vạch dừng trước vạch sang đường (xe đi bên trái).
  Cầu cạn và đường ray trên cao có trụ đỡ, lan can và dốc lên xuống.
- Phần tháp (`building:part`) lấy kiểu mặt tiền của nhà mẹ. Phần cao từ 45 m thành tường kính.
- Chi tiết mặt tiền (`facade_details.py`) bám đúng lưới cửa sổ của shader `M_TokyoFacade`. Không đặt chi tiết lên tường
  chung với nhà bên cạnh. Chỉ nhà trong vùng lõi có chi tiết.
- Hệ trục: X = đông, Y = nam, Z = lên (cm). Gốc tọa độ là 35,6595 N, 139,7005 E.

## Số liệu thực tế so với kế hoạch

| | Kế hoạch | Bản này |
|---|---|---|
| Vùng chơi | 1,1 × 1,1 km | 1,1 km lõi + 150 m vành ngoài (tường vô hình ở ±700 m) |
| Nhà | ~1.801 | 3.674 trong vùng dữ liệu (2.012 trong vùng lõi) |
| Cửa vào nhà | ~1.783 | 2.037 (98 trong số đó là cửa hàng tầng trệt Center Gai) |
| Ô bản đồ | 35 | 36 (lưới 6 × 6, mỗi ô 250 m) |
| Tam giác | ~86k | ~963k (nhiều hơn do có cầu cạn, bó vỉa, vạch kẻ đường, đồ vật phố và phố Center Gai) |
| Đèn đường | ~910 | 1.241 (13 cột trong số đó là kiểu riêng của Center Gai) |
| Chỗ đỗ xe | 42 | 86 (trong 61 bãi đỗ ngoài trời) |
| Loại nội thất | 11 | 11 |

Các con số lệch vì dữ liệu OSM hiện tại chi tiết hơn lúc lập kế hoạch.

## C++ (Source/TokyoTrip)

| Class | Vai trò |
|---|---|
| `ATokyoGameMode` | chọn pawn, controller và HUD; tạo City và DayNight nếu level chưa có |
| `ATokyoPlayerController` | ví, menu mua bán, thang máy, vào/ra nhà, lên/xuống xe, karaoke, lưu game |
| `ATokyoCharacter` | đi bộ góc nhìn thứ nhất, đèn pin, nhấc và ném đồ vật, chụp ảnh. Chuột mượt, nhịp bước và rung tay nhẹ, độ sâu trường ảnh tự lấy nét. Input Enhanced tạo hoàn toàn trong code |
| `ATokyoCar` | xe Chaos Vehicles, camera trong cabin (ghế phải) và camera sau xe, sơn clear coat, đèn pha LED và đèn phanh |
| `ATokyoCity` | đọc `shibuya_world.json`: cửa (ISM), đèn đường, máy bán nước, hòm thư, con dấu, tượng Hachikō và Moyai, xe đỗ, tường biên (cổng Center Gai nằm trong ô bản đồ); mô hình bo tròn `City_*` chỉ để nhìn (khối cũ ẩn nhưng vẫn va chạm và bấm E), áp phích giấy, rèm noren |
| `ATokyoInterior` | dựng nội thất từ khối cơ bản, đặt 1 km dưới mặt đường; 11 loại phòng |
| `ATokyoDayNight` | quỹ đạo mặt trời thật của Tokyo, **một** DirectionalLight (mặt trời ban ngày, mặt trăng ban đêm), preset giờ (phím N), thời tiết (phím R), độ ướt mặt đường, mưa quanh camera, sương mù, ánh sáng ô nhiễm đô thị ban đêm, phơi sáng, bloom và cân bằng trắng theo giờ, cập nhật `MPC_TokyoTime` |
| `ATokyoStreetDressing` | 1.175 cây (instanced, lá đung đưa theo gió), 10 xe buýt bật đèn, 17 đèn RectLight hắt màu của màn hình LED theo đúng khung hình đang chiếu |
| `ATokyoFacadeDetail` | đọc `shibuya_facade.json/.bin`, dựng 157.289 chi tiết mặt tiền bằng 12 Instanced Static Mesh (Nanite, không va chạm), khoảng cách ẩn theo mức chất lượng |
| `TokyoGraphics` | 5 mức chất lượng (phím G): Scalability của Unreal, độ phân giải TSR theo màn hình, chất lượng Lumen; tự đo phần cứng lần đầu chạy |
| `ATokyoHUD` | HUD vẽ bằng Canvas với font Roboto có dấu tiếng Việt; luôn hiện dòng ghi công OpenStreetMap |
| `UTravelComponent` | tiền, túi đồ, con dấu, nhật ký |
| `UTokyoSaveGame` | dữ liệu lưu |
| `ITokyoUsable` | giao diện chung cho mọi vật có thể bấm E |

Thêm vào đó: `TokyoData` (thực đơn, giá, lời karaoke, nhật ký) và 2 class bánh xe.

## Đồ họa và hiệu năng

`Config/DefaultEngine.ini` đã bật sẵn Lumen, ray tracing phần cứng (card không có thì Unreal tự dùng Lumen phần mềm),
Virtual Shadow Maps, Nanite và TSR. Độ phân giải vẽ, bóng, Lumen và bộ nhớ texture đi theo **5 mức chất lượng** (phím G):

| Mức | Scalability | Độ phân giải vẽ (trước TSR) | Lumen | Chi tiết mặt tiền |
|---|---|---|---|---|
| Thấp | Low | cao 720 px (tối thiểu 50%) | Unreal tắt Lumen ở mức này | ẩn sớm (×0,45), chi tiết nhỏ không đổ bóng |
| Trung bình | Medium | 900 px (≥ 50%) | Unreal tắt Lumen ở mức này | ×0,65, chi tiết nhỏ không đổ bóng |
| Cao | High | 1080 px (≥ 50%) | chất lượng 1,0 | ×0,85 |
| Rất cao | Epic | 1440 px (≥ 58%) | 1,5, phản chiếu hit lighting | ×1,0 |
| Điện ảnh | Cinematic | 2160 px (≥ 67%) | 2,0, phản chiếu hit lighting | ×1,4 |

Lần đầu chạy bản game (không phải Editor), Unreal chạy benchmark phần cứng để tự chọn mức. Mức đã chọn lưu trong
`GameUserSettings.ini`. Pool texture và độ làm nét theo mức nằm trong `Config/DefaultScalability.ini`.

### Những gì đã làm cho giống ngoài đời

- **Một nguồn sáng trời duy nhất:** một DirectionalLight làm mặt trời ban ngày và mặt trăng ban đêm (hướng chỉ đổi khi
  cường độ bằng 0). Không còn cảnh báo *Multiple directional lights*. Đèn nhân tạo (đèn đường, màn hình, biển hiệu) giữ nguyên.
- **Đơn vị ánh sáng vật lý:** mặt trời 110.000 lux, đèn đường 4.000 lm, cửa sổ, biển hiệu và màn hình tính bằng nit (cd/m²).
  Nhờ vậy tỉ lệ sáng giữa bầu trời giờ xanh, đèn đường, neon và màn hình giống ngoài đời. Bầu trời do SkyAtmosphere tính
  (tán xạ Rayleigh + Mie, nhiều hạt bụi kiểu đô thị).
- **Texture quét từ ảnh chụp vật liệu thật (Poly Haven, CC0), đúng kích thước ngoài đời:**

  | Bộ | Bản quét | Kích thước 1 tấm |
  |---|---|---|
  | Nhựa đường (đường, vạch sơn, đá ray) | `asphalt_01` | 2,08 m |
  | Gạch lát vỉa hè | `concrete_pavement` | 1,8 m |
  | Bê tông (bó vỉa, cầu cạn, mái, cột) | `concrete_floor_worn_001` | 3 m |
  | Gạch ốp mặt tiền (xoay nằm ngang kiểu Nhật) | `rectangular_facade_tiles` | 2 m |
  | Vữa mặt tiền | `white_stucco_02` | 1,8 m |
  | Cỏ công viên (lá rụng mùa thu) | `leafy_grass` | 2 m |
  | Vỏ cây keyaki | `japanese_zelkova_bark` | 1,8 m |

  `fetch_scans.py` không dùng ảnh nguyên bản. Script làm phẳng chỗ sáng tối lớn trong ảnh chụp (để khi lát lặp không lộ
  ô vuông) và đưa độ sáng trung bình (albedo) về mức vật lý: nhựa đường 0,10, gạch lát 0,31, bê tông 0,39.
  Script cũng giảm độ bão hòa để màu do vật liệu quyết định, rồi đóng gói AO/độ nhám/độ cao vào một texture.
  `tokyo_import.py` đọc `MapData/Textures/sources.json` để đặt tỉ lệ UV theo kích thước thật.
  Muốn quay về toàn bộ texture sinh bằng code: `python make_textures.py --procedural`, rồi chạy lại `tokyo_import.py --reimport`.
- **Chi tiết mặt tiền bằng hình học thật** (không phải vẽ bằng vật liệu): khung nhôm hoặc bê tông quanh cửa sổ có bậu và
  gờ che nắng, nẹp đố kính và lam đứng trên tường kính, cục nóng máy lạnh có giá đỡ, ống thoát nước mưa, chụp thông gió,
  đố kính và mái hiên của cửa hàng, mái che lối vào nhà ga và văn phòng. 12 mô-đun, 157.289 instance, đổ bóng thật.
- **Vật liệu PBR viết bằng HLSL:**
  - Nhựa đường có đá dăm, vết nứt, vệt bánh xe, vạch kẻ mòn, nắp cống. Độ nhám tăng ở góc nhìn sát mặt đường.
    Khi ướt thì vũng nước đọng ở chỗ trũng và gợn sóng theo hạt mưa.
  - Kính mặt tiền có *interior mapping*: nhìn vào thấy phòng có chiều sâu, đồ đạc, rèm, đèn, TV. Mỗi nhà có loại kính
    riêng (trong, xanh, phản quang), hốc cửa sổ có chiều sâu (parallax), đèn từng phòng khác màu và độ sáng.
  - Sơn xe *clear coat*: lớp sơn kim loại có vảy nhũ, lớp bóng trong suốt bên trên, có giọt nước khi mưa.
  - Lá cây dùng *two-sided foliage*: ánh sáng xuyên qua lá. Lá đung đưa theo gió.
  - Chống răng cưa cho vạch kẻ, cửa sổ và LED bằng cách lọc theo kích thước điểm ảnh.
- **Ánh sáng màu từ màn hình LED:** mỗi màn hình có một RectLight đổi màu theo khung hình đang chiếu, hắt xuống đường, xe và mặt tiền.
- **Lumen GI và phản chiếu bằng ray tracing phần cứng** (hit lighting cho phản chiếu), Virtual Shadow Maps, contact shadow.
  Sương mù thể tích tạo quầng sáng quanh đèn.
- **Hậu kỳ kiểu ảnh chụp thật** (máy ảnh hoặc điện thoại tốt, không phải kiểu phim): tonemapper Filmic mặc định của UE5,
  màu trung tính, phơi sáng tự động trong khoảng EV100 theo giờ, local exposure nhẹ, bloom nhẹ, vignette và motion blur
  rất nhẹ. Không có quang sai màu, hạt phim hay lens flare giả. Độ sâu trường ảnh chỉ bật khi chụp ảnh (phím P).
  Khử răng cưa bằng TSR, độ làm nét theo mức chất lượng.

### Thành phố lung linh (đồ vật bo tròn, cây, màu, giấy và vải)

Chi tiết và ảnh trước/sau: [`docs/THANH_PHO_LUNG_LINH.md`](docs/THANH_PHO_LUNG_LINH.md).

- **Đồ vật bo tròn:**
  - Các đồ vật mới: đèn đường cổ cong, máy bán nước có chai, hòm thư đỉnh vòm, đèn lồng có gân, torii xà cong, cửa kính
    hai cánh, hộp đèn biển hiệu, bàn đóng dấu, tượng tạc mượt.
  - Chúng thay khối hộp **chỉ về hình**: va chạm và bấm E vẫn dùng khối cũ (ẩn đi).
  - Tắt `bUseRoundProps` trên actor `TokyoCity` để quay lại khối cũ.
- **Cây:** tán gồm nhiều khối tròn, lá nhỏ phủ dày, bóng tròn mềm. Lá ngoài sáng ấm, ruột tán xanh đậm, pha màu theo chùm.
- **Màu:**
  - Mỗi tòa nhà thêm một màu nhấn từ bảng 8 màu hài hòa, có dải chân đế và gờ sàn sáng.
  - Đồ vật dùng hai tông màu.
  - Hậu kỳ tăng nhẹ độ bão hòa và tương phản (vùng sáng ấm, vùng tối lạnh).
- **Vật liệu như ngoài đời** (`M_TokyoProp`): sơn, nhựa, kim loại chải, gỗ, đá, đồng gỉ xanh, giấy/bạt, đều ướt khi mưa.
- **Giấy và vải có chuyển động:**
  - 905 áp phích giấy dán cạnh cửa: phai màu, nếp gấp, mép rách, mép dưới bay theo gió.
  - 469 rèm noren vải canvas đung đưa ở quán nhậu và quán ăn.
  - Băng rôn và biển sơn có chất vải bạt.

### Chỉnh theo ý

Chọn actor trong level rồi sửa ở bảng *Details*:
- **TokyoDayNight:** `StartPreset` (Day, GoldenHour, BlueHour, Night; Custom thì dùng `Hour` hoặc giờ trong file lưu),
  `DayHour` (mặc định 10,5), `DayOfYear` (mặc định 200 = 19/7; -1 = hôm nay), `GoldenHourSunElevation`, `BlueHourSunElevation`, `NightHour`, `GameMinutesPerSecond`, `Weather`,
  `InitialWetness` (0 = đường khô), `Season` (0 = lá xanh mùa hè, 1 = cuối thu, -1 = theo ngày thật),
  `DayExposureBias`, `NightExposureBias`, `Day/NightMinEV100`, `Day/NightMaxEV100`, `DayBloom`, `NightBloom`,
  `DayWhiteTemp`, `NightWhiteTemp`, `DayGrain`, `NightGrain` (hạt nhiễu cảm biến, 0 = tắt), `LightPollution`,
  `SunLux`, `MoonLux`.
- **TokyoFacadeDetail:** `CullDistanceScale`, `SmallDetailCullDistance`, `bSmallDetailShadows`. Sau khi sửa, bấm *Rebuild*.
  Muốn tắt hẳn chi tiết mặt tiền thì tick *Actor Hidden In Game*.
- **TokyoStreetDressing:** `ScreenNits`, `bScreenShadows` (màn hình đổ bóng: đẹp hơn nhưng nặng hơn), `TreeCullDistance`,
  `BusHeadLumens`. Sau khi sửa, bấm nút *Rebuild*.
- **Độ sáng cửa sổ, biển hiệu:** mở `M_TokyoFacade`, `M_TokyoSign`, `M_TokyoScreen` và sửa `WindowGlow`, `ShopGlow`,
  `SignGlow`, `ScreenGlow` (đơn vị nit), `LitFraction`.

### Thiếu FPS (thử theo thứ tự)

1. Bấm **G** để hạ một mức chất lượng. Đo bằng `stat unit` và `stat gpu` trong console (phím `~`).
2. Nếu có plugin DLSS hoặc FSR thì bật chế độ *Quality* thay cho TSR.
3. Sửa `r.RayTracing=False` và `r.Lumen.HardwareRayTracing=False` trong `Config/DefaultEngine.ini`. Lumen vẫn chạy bằng phần mềm.

**Muốn nét hơn:** chọn mức Rất cao hoặc Điện ảnh (phím G).

## Giới hạn và rủi ro, nói thẳng

- **Mã C++ chưa được biên dịch**, kể cả các class mới của bản Photorealism V1.0 (`TokyoFacadeDetail`, `TokyoGraphics`).
  Bộ mã này được viết trong môi trường không có Unreal Engine.
  Tôi đã rà soát kỹ, nhưng lần build đầu có thể vẫn cần sửa vài lỗi nhỏ, ví dụ thiếu `#include` hoặc tên hàm đổi giữa các bản 5.x.
  Nếu gặp lỗi, Output/Error List của Visual Studio sẽ chỉ đúng dòng cần sửa.
- **`tokyo_import.py` cũng chưa được chạy trong Editor thật.** Tên thuộc tính Python có thể khác đôi chút giữa các bản 5.x.
  Script bọc các chỗ dễ đổi bằng `try` và ghi cảnh báo vào Output Log, thay vì dừng hẳn.
  Mã HLSL của 33 vật liệu đã được kiểm tra bằng bộ giả lập API `unreal` và biên dịch thử, 0 lỗi, nhưng chưa qua trình biên dịch
  vật liệu của Unreal. Nếu một vật liệu báo lỗi, Output Log sẽ ghi tên vật liệu và dòng HLSL.
- **Ánh sáng và màu chưa được ngắm trên máy thật.** Các thông số (lux, nit, phơi sáng) được chọn theo số liệu ngoài đời.
  Có thể bạn vẫn cần chỉnh một chút theo mắt (xem phần *Chỉnh theo ý*).
- **Phần đã được kiểm tra thật:**
  - dữ liệu OSM đã tải về;
  - texture và mô hình cây, xe buýt được sinh ra và kiểm tra bằng script. Texture quét đã kiểm tra: lát khít không lộ
    đường nối, đúng chiều normal DirectX, độ sáng trung bình đúng mức đặt ra;
  - 36 ô `.glb` qua được `check_mesh.py` và gltf-validator của Khronos, 0 lỗi, 0 cảnh báo;
  - ảnh xem thử bằng three.js cho thấy nhà, đường, bó vỉa, cầu cạn, cửa và đèn nằm đúng chỗ, và các chi tiết mặt tiền
    nằm khít quanh cửa sổ và trên tường (ảnh trước/sau trong `docs/anh/`; không phải ảnh chụp từ Unreal).
- Mặt đất phẳng vì chưa có dữ liệu cao độ. Dốc Dōgenzaka ngoài đời là dốc thật, trong game thì bằng phẳng.
- Không có NPC và xe chạy tự động (NPC hoãn theo yêu cầu). Xe buýt chỉ đỗ bên đường.
- Chiều cao và công năng của nhà là ước lượng khi OSM thiếu thông tin.
- Vào nhà là dịch chuyển tới phòng nội thất bên dưới bản đồ. Cửa sổ nhìn từ trong nhà ra là ánh sáng giả, không thấy phố thật.

## Bản quyền dữ liệu

Texture quét lấy từ **Poly Haven** (https://polyhaven.com), giấy phép **CC0 1.0** (tài sản công cộng, không bắt buộc ghi công).
Tên từng bản quét, trang gốc và tác giả có trong `MapData/Textures/sources.json`. Cảm ơn Charlotte Baglioni,
Dario Barresi, Dimitrios Savva, Rico Cilliers và Jan Burghardt.

Ảnh chụp phố Center Gai dùng để đối chiếu (Wikimedia Commons) **không nằm trong game**.
Danh sách ảnh, tác giả và giấy phép có trong `docs/CENTER_GAI.md`. Ảnh so sánh trong `docs/anh/cg_*.jpg` chỉ dùng ảnh CC0.

Dữ liệu bản đồ © **OpenStreetMap contributors**, cấp phép **ODbL 1.0** (https://www.openstreetmap.org/copyright).
Dòng ghi công này luôn hiện ở góc màn hình trong game, kể cả khi ẩn HUD để chụp ảnh. Đừng xóa nó.

Nếu bạn phát hành công khai `shibuya_world.json` hoặc các ô `.glb`, đó là cơ sở dữ liệu phái sinh từ OSM và phải đi kèm
giấy phép ODbL. Bản thân game là "tác phẩm tạo ra từ dữ liệu" (Produced Work), chỉ cần giữ dòng ghi công.
