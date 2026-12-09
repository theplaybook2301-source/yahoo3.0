# Giai đoạn 1: Kiểm tra đồ họa dự án TokyoTrip (Shibuya, Unreal Engine 5.8)

Ngày kiểm tra: 09/12/2026. Giai đoạn này chỉ đọc mã và cấu hình, **chưa sửa file nào của dự án**.
File này là báo cáo, không phải mã.

> Các vấn đề nêu ở đây đã được xử lý ở Giai đoạn 2–7. Xem [`NANG_CAP_DO_HOA_V1.md`](NANG_CAP_DO_HOA_V1.md):
> sửa file nào, vì sao, việc cần làm trong Editor và phần nào chưa làm.
> Giai đoạn tiếp theo dựng lại phố Center Gai theo ảnh chụp thật: xem [`CENTER_GAI.md`](CENTER_GAI.md).

Dữ liệu đầu vào:
- **Ảnh 1:** level Shibuya trong Editor trên máy mới (UE 5.8 tại `F:\UE\UE_5.8`), lúc chạng vạng, 46 actor.
  Trên khung nhìn có cảnh báo "Multiple directional lights are competing…".
- **Ảnh 2:** ảnh chụp thật giao lộ Scramble ban ngày, trời nắng, đông người.
- **Mã nguồn:** 12 class C++ (8.426 dòng), `tokyo_import.py` (2.125 dòng, tạo 28 vật liệu và dựng level),
  7 công cụ Python dựng dữ liệu (`Tools/`), `Config/*.ini`.

---

## 0. Tóm tắt

Dự án đã chạy được trên UE 5.8: C++ build xong, script dựng được bản đồ (sau khi sửa lỗi clear coat).
So với ảnh thật, có 6 vấn đề lớn, xếp theo mức ảnh hưởng tới hình ảnh:

| # | Vấn đề | Hậu quả nhìn thấy |
|---|---|---|
| 1 | **Nhà là khối hộp phẳng.** Cửa sổ, khung, kính, nội thất đều chỉ vẽ bằng shader trên mặt tường phẳng. Cả thành phố chỉ có khoảng 0,9 triệu tam giác. | Nhà trông như hộp dán hình, không có độ sâu cửa sổ, không có bóng đổ từ khung, gờ, ban công |
| 2 | **Mỗi ô 250 × 250 m là một mesh duy nhất** (36 mesh cho cả thành phố, mỗi mesh chứa hàng chục toà nhà). | Lumen không chia được surface cache theo từng nhà nên GI phẳng, mặt tiền tối và đều màu. Kính phản chiếu kém. Không loại bỏ (cull) được từng nhà |
| 3 | **Hai đèn định hướng** cùng độ ưu tiên: `Sun` của level và `MoonLight` trong `TokyoDayNight` | Cảnh báo trên màn hình. Engine phải tự chọn đèn cho sương mù thể tích và vật trong suốt |
| 4 | **Chỉ có kiểu sáng chạng vạng.** Ảnh mẫu là ban ngày nắng gắt | Bầu trời tím, ánh sáng phẳng, không có nắng và bóng rõ như ảnh thật |
| 5 | **Kính và cửa hàng tầng trệt:** mọi ô kính đều F0 = 0,04. Cửa sổ văn phòng sáng trắng đều. Kệ hàng sau kính có màu ngẫu nhiên sặc sỡ | Toà kính trông như lưới thẻ trắng. Tầng trệt hiện "ô màu" như hoa giấy (thấy rõ ở ảnh 1) |
| 6 | **Hậu kỳ thiên về điện ảnh:** quang sai màu, vignette, hạt phim, lens flare, DoF tự lấy nét f/2 | Hình giống phim hơn ảnh chụp |

---

## 1. Kiến trúc hiện có

### 1.1 Class C++ (`Unreal/TokyoTrip/Source/TokyoTrip`)

| Class | Vai trò | Liên quan đồ họa |
|---|---|---|
| `TokyoDayNight` | Quỹ đạo mặt trời theo Tokyo, thời tiết (quang/mây/mưa/giông), độ ướt, sương mù, phơi sáng, mưa | **Có**: xoay `Sun`, tạo thêm `MoonLight`, chỉnh fog, PPV, MPC |
| `TokyoStreetDressing` | Cây (ISM), xe buýt đỗ, 17 RectLight của màn hình LED | **Có**: ánh sáng màu từ màn hình, đèn xe buýt |
| `TokyoCity` | Cửa vào nhà (1.783), 1.233 đèn đường (bật thật ~48 đèn gần nhất), máy bán nước, hòm thư, con dấu, xe đỗ | **Có**: bể đèn điểm |
| `TokyoCharacter` | Góc nhìn thứ nhất, WASD, camera mượt, rung nhẹ, DoF tự lấy nét | **Có**: DoF |
| `TokyoCar` | Xe lái được (gói Vehicle), đèn pha, đèn hậu, sơn | Có (đèn, vật liệu sơn) |
| `TokyoInterior` | Nội thất khi vào nhà (dựng dưới bản đồ) | Có (ánh sáng trong nhà) |
| `TokyoPlayerController`, `TokyoHUD`, `TravelComponent`, `TokyoData`, `TokyoSaveGame`, `TokyoUsable`, `TokyoGameMode` | Gameplay: tiền, đồ ăn, đóng dấu, nhật ký, lưu game, HUD | Không (phải giữ nguyên) |

### 1.2 Đường ống dữ liệu (không có asset mua ngoài)

```
OSM (Data/shibuya_osm.json.gz)
  └─ Tools/build_tiles.py + street_props.py ─→ 36 ô .glb + shibuya_world.json
Tools/make_textures.py (code) + fetch_scans.py (scan CC0) ─→ 39 texture
Tools/make_props.py ─→ cây, xe buýt, ống mưa (.glb)
Content/Python/tokyo_import.py (chạy trong Editor) ─→ texture, MPC_TokyoTime, 28 vật liệu, mesh, level /Game/Shibuya
```

Điểm quan trọng: **level và vật liệu được dựng lại hoàn toàn bằng script**. Mọi nâng cấp đồ họa nên đi qua
các script này (hoặc C++), không sửa tay trong Editor, nếu không lần chạy script sau sẽ ghi đè.

### 1.3 Gameplay phải giữ nguyên

Đi bộ, chạy, nhảy, mở cửa vào nhà, thang máy, mua bán (tiền mặt, thẻ IC, ATM), đồ ăn, đền, karaoke, đóng dấu,
nhật ký, lái xe, chụp ảnh, đèn pin, đổi thời tiết (R), tua giờ (T), lưu tiến trình.

---

## 2. Cấu hình render (`Config/DefaultEngine.ini`)

| Mục | Giá trị hiện tại | Đánh giá |
|---|---|---|
| RHI | DX12, SM6 | Đúng cho Lumen HW RT và Nanite |
| GI / phản chiếu | Lumen / Lumen | Đúng |
| Ray tracing phần cứng | `r.RayTracing=True`, `r.Lumen.HardwareRayTracing=True` | Đẹp nhưng nặng. **Máy mới chưa biết card**, nếu không phải RTX/RDNA2+ thì engine tự tắt, Lumen chạy phần mềm |
| Bóng | Virtual Shadow Maps | Đúng |
| Khử răng cưa | TSR (`r.AntiAliasingMethod=4`) | Đúng |
| Nanite | Bật cho dự án | Đúng, nhưng hình học hiện quá ít để Nanite có ích |
| Distance field | `r.GenerateMeshDistanceFields=True`, `r.Lumen.TraceMeshSDFs=1` | Với mesh 250 m, distance field độ phân giải rất thấp (xem mục 6) |
| Độ phân giải render | `r.ScreenPercentage=67` trong `[SystemSettings]` | **Cố định cho mọi máy**, ghi đè thiết lập Scalability |
| Texture pool | `r.Streaming.PoolSize=3000` | Cố định cho card 8 GB |
| Sương mù thể tích | ô 12 px, 96 lát | Đẹp, khá nặng |
| Scalability | **Không có `DefaultScalability.ini`** | Chưa có các mức Cinematic/Ultra/High/Medium/Low riêng |
| Phiên bản | `TokyoTrip.uproject` ghi `"EngineAssociation": "5.7"` | Đang chạy bằng 5.8, nên cập nhật |

---

## 3. Ánh sáng

### 3.1 Danh sách nguồn sáng

| Nguồn | Tạo bởi | Thông số |
|---|---|---|
| `Sun` (DirectionalLight) | `tokyo_import.py` | 85.000 lux, Movable, *Atmosphere Sun Light*, góc nguồn 0,6°, bóng mây |
| `MoonLight` (DirectionalLightComponent) | `TokyoDayNight.cpp` (dòng 50) | 0,3 lux, không đổ bóng, không phải đèn khí quyển |
| SkyLight | script | Real-time capture |
| SkyAtmosphere | script | Mie đô thị (0,0065), dị hướng 0,82 |
| ExponentialHeightFog | script | Sương thể tích bật, màu inscattering = 0 (để khí quyển tự tính) |
| VolumetricCloud | script | Vật liệu mặc định của engine |
| Đèn đường | `TokyoCity` | Bể 48 đèn điểm, 4.000 lm |
| Màn hình LED | `TokyoStreetDressing` | 17 RectLight đổi màu theo khung hình, không đổ bóng |
| Xe buýt, xe | `TokyoStreetDressing`, `TokyoCar` | Spot (đèn pha) + point (đèn hậu) |

### 3.2 Nguyên nhân cảnh báo "Multiple directional lights are competing…"

Level có **hai** đèn định hướng: actor `Sun` và component `MoonLight` mà `ATokyoDayNight` tự tạo trong constructor.
Cả hai đều có `ForwardShadingPriority` mặc định bằng 0. Renderer chỉ dùng **một** đèn định hướng cho forward shading,
vật trong suốt (mưa), nước và sương mù thể tích. Khi hai đèn bằng điểm ưu tiên, engine báo cảnh báo rồi tự chọn
theo độ sáng. `MoonLight` vẫn được đăng ký vào scene kể cả khi cường độ bằng 0, nên cảnh báo hiện cả ban ngày.

**Hướng sửa (Giai đoạn 2):** chỉ giữ **một** đèn định hướng. Ban ngày đèn này là mặt trời. Khi mặt trời xuống dưới
khoảng −8°, chính đèn đó chuyển sang hướng, màu và cường độ của mặt trăng, có chuyển tiếp mượt. Như vậy:
- hết cảnh báo, sương mù thể tích và mưa luôn dùng đúng đèn;
- SkyAtmosphere tự vẽ đĩa trăng và bầu trời đêm theo đèn;
- đèn đường, neon, cửa hàng, màn hình vẫn giữ nguyên (đều là đèn điểm, spot, rect hoặc emissive).

Thêm một lớp an toàn: đặt `ForwardShadingPriority` của `Sun` cao hơn bằng reflection, nếu thuộc tính đó có trong
bản engine. Tôi không giả định chắc chắn tên thuộc tính trong 5.8.

### 3.3 Các vấn đề ánh sáng khác

- **Chỉ có chế độ chạng vạng:** `bStartAtBlueHour = true` là mặc định. Chưa có chế độ "ban ngày như ảnh chụp":
  mặt trời cao khoảng 100.000 lux, mây tích (cumulus), phơi sáng ban ngày.
- **Phơi sáng tự động quá rộng:** histogram từ −4 đến +15 EV. Ảnh thật có mức phơi sáng ổn định theo thời điểm
  (ban ngày khoảng EV 13–15), nên dải rộng làm hình bị "thở" sáng tối khi quay camera.
- **Mây:** dùng vật liệu mây mặc định của engine. Ảnh mẫu có mây tích trắng rõ khối trên nền trời xanh đậm.

---

## 4. Vật liệu (28 vật liệu, tạo bằng HLSL trong node Custom)

| Vật liệu | Hiện trạng | Vấn đề so với ảnh thật |
|---|---|---|
| `M_TokyoFacade` | Một vật liệu cho 8 kiểu nhà: gạch ốp, tấm ốp, vữa (texture scan). Cửa sổ, khung, rèm, nội thất (*interior mapping*) đều vẽ trong shader | Không có độ sâu thật. Mọi kính F0 = 0,04, không có kính phản quang. Cửa sổ văn phòng sáng trắng đều. Kệ hàng màu ngẫu nhiên. Shader rất nặng (mục 6) |
| `M_TokyoRoad`, `M_TokyoMarking` | Nhựa đường scan + vết nứt, vá, vệt bánh xe, vũng nước, gợn mưa | Tốt. Vạch qua đường ngựa vằn cần to, trắng, mòn như kiểu Nhật (vạch 45 cm) |
| `M_TokyoSidewalk`, `M_TokyoFootway` | Gạch lát scan, có Tint | Tốt. Ảnh 1 bị ám xanh do ánh màn hình và trời tím |
| Bê tông (`Curb`, `Bridge`, `Roof`, `Concrete`) | Scan + bẩn | Thiếu vệt nước mưa chảy dưới bậu cửa sổ, mòn cạnh |
| `M_TokyoMetal` | Bảng 5 màu kim loại | Thiếu xước, bụi |
| `M_TokyoSign`, `M_TokyoScreen`, `M_TokyoSignal` | Emissive theo nit, lọc chống răng cưa | Tốt |
| `M_TokyoBark`, `M_TokyoLeaves` | Vỏ keyaki scan, lá two-sided foliage, gió | Tốt |
| `M_TokyoCarPaint`, `M_TokyoBusPaint` | Clear coat | Trên 5.8 dùng giá trị mặc định của engine (lớp bóng 1,0, nhám 0,1) vì Python không nối được |
| Kính xe, đèn xe, lốp, viền, mưa | Đơn giản | Ổn |

**Chưa có Material Instance:** mỗi vật liệu là một vật liệu gốc có tham số. Muốn chỉnh theo kiểu nhà trong Editor
thì nên tạo thêm instance. Hiện mọi khác biệt giữa các nhà nằm trong bảng của shader.

---

## 5. Môi trường

| Hạng mục | Hiện trạng |
|---|---|
| Hình học | 36 ô, tổng khoảng **902.000 tam giác**, mỗi ô là **1 mesh** với khoảng 13 slot vật liệu (62 MB .glb) |
| Nhà | Khối đùn từ footprint OSM theo chiều cao. Có tường chắn mái, máy lạnh/bồn nước trên mái, ban công chung cư |
| Cửa sổ | **Không có hình học**, chỉ có shader |
| Đồ vật phố (gắn vào ô) | Biển hiệu đứng và ngang, 17 màn hình LED, cột điện bê tông và dây điện, đèn giao thông kiểu Nhật, rào ống trắng, gạch dẫn đường, nắp cống |
| Cây | 1.175 cây ISM (keyaki, ginkgo, phong), gió trong 60 m |
| Xe | Xe buýt đỗ (ISM). Xe lái được nếu có gói Vehicle. **Không có xe chạy tự động** |
| Người | **Không có NPC**, đúng yêu cầu ban đầu của bạn ("không có NPC") |

Ảnh mẫu khác ở chỗ: tường kính (curtain wall) có đố dọc, nhiều tầng quảng cáo nối tiếp, mái che cửa hàng,
biển dọc dày đặc, và đám đông người đi bộ.

---

## 6. Điểm nghẽn hiệu năng (ước lượng từ mã, **chưa đo trên máy thật**)

| Hạng mục | Lý do | Mức |
|---|---|---|
| Shader mặt tiền | Khoảng 250 dòng HLSL mỗi pixel tường: interior mapping, rèm, đèn, kính. Lumen hit lighting còn tính lại shader này tại điểm phản chiếu | Cao |
| Lumen HW RT + *Hit Lighting for Reflections* | Phản chiếu chính xác nhưng tốn nhất | Cao |
| Mesh 250 m | Surface cache và distance field của Lumen phân giải thấp. Không cull được từng nhà. Thay đổi nhỏ cũng phải build lại cả ô | Trung bình (ảnh hưởng chất lượng nhiều hơn tốc độ) |
| Sương mù thể tích ô 12 px | Mọi đèn điểm và rect trong vùng sương đều tốn thêm | Trung bình |
| Đèn động | 48 đèn đường, 17 rect màn hình, đèn xe buýt (không đổ bóng, đã hạn chế) | Thấp đến trung bình |
| Mưa trong suốt | 3 lớp ống mưa | Thấp |
| VSM | Tile tĩnh nên cache tốt. Cây có WPO giới hạn 60 m | Thấp |

Cần đo trên máy bạn bằng `stat unit`, `stat gpu`, `ProfileGPU` hoặc Unreal Insights.

---

## 7. Tương thích UE 5.8

| Hạng mục | Trạng thái |
|---|---|
| `MaterialProperty.MP_CUSTOM_DATA0/1` bị ẩn với Python | **Đã sửa** (commit `tokyo_import: work on UE 5.8…`) |
| Nhập JPEG/glTF qua Interchange | Chạy được (log máy mới) |
| Tên thuộc tính Python đổi giữa các bản | Script đã bọc bằng `try_set`. Mục nào không đặt được sẽ có cảnh báo vàng trong log |
| `EngineAssociation` 5.7 | Nên đổi sang 5.8 |
| `ForwardShadingPriority` | Sẽ đặt qua reflection, không gọi trực tiếp, để không lỗi biên dịch nếu tên khác |
| Substrate | Dự án không bật. Vật liệu biên dịch được trên 5.8 |
| Biên dịch C++ | Đã build được trên máy mới. Tôi **không biên dịch được** trong môi trường này (không có Unreal), nên mọi thay đổi C++ phải được bạn build lại |

---

## 8. So sánh với ảnh thật (ảnh 2)

| Yếu tố | Ảnh thật | Game hiện tại | Hướng xử lý |
|---|---|---|---|
| Thời điểm | Trưa, nắng, trời xanh, mây tích | Chạng vạng tím | Chế độ Ngày / Giờ xanh / Đêm (Giai đoạn 2) |
| Toà kính | Tường kính có đố, phản chiếu trời và nhà bên, màn hình lớn gắn mặt tiền | Hộp phẳng, kính xám, lưới đèn trắng | Hình học cửa sổ và curtain wall, kính phản quang theo toà (Giai đoạn 3–4) |
| Tầng trệt | Cửa hàng sáng, mái che, biển hộp đèn | Kính "hoa giấy" | Nội thất cửa hàng thật hơn, mái che, khung kính (3–4) |
| Vạch qua đường | Ngựa vằn to, trắng | Vạch mảnh, mờ | Vạch kiểu Nhật (3) |
| Biển hiệu | Dày đặc nhiều tầng | Có nhưng thưa hơn | Tăng mật độ quanh Scramble (4) |
| Người | Đám đông | Không có (theo yêu cầu cũ) | **Cần bạn quyết định** (mục 10) |
| Thương hiệu | Yakult, Starbucks, Tsutaya, DHC… | Tên hư cấu | Giữ tên hư cấu, không dùng logo thật |

---

## 9. Kế hoạch nâng cấp (Giai đoạn 2–7), xếp theo ảnh hưởng tới hình ảnh

### Giai đoạn 2: Ánh sáng và render
1. **Một đèn định hướng duy nhất** (mặt trời ban ngày, mặt trăng ban đêm, chuyển mượt). Thêm `ForwardShadingPriority`
   qua reflection. File: `TokyoDayNight.h/.cpp`, `tokyo_import.py` (đặt thuộc tính cho `Sun`).
2. **Chế độ thời điểm:** Ngày (như ảnh mẫu) / Giờ xanh / Đêm. Có thuộc tính `StartPreset` và phím chuyển nhanh.
   File: `TokyoDayNight`, `TokyoCharacter` (phím), `TokyoHUD` (dòng trợ giúp).
3. **Cân chỉnh ban ngày:** cường độ nắng theo độ cao mặt trời, mây tích, sương xa (aerial perspective) như ảnh,
   SkyLight. File: `TokyoDayNight.cpp`, `tokyo_import.py`.
4. **Lumen/VSM** theo mức chất lượng (chuẩn bị cho Giai đoạn 6). `EngineAssociation` → 5.8.

### Giai đoạn 3: Vật liệu
1. **Kính theo toà:** trong, low-e xanh nhạt, phản quang xanh, đồng, gương. F0 từ 0,04 đến khoảng 0,25. Ban ngày kính
   phản quang che bớt nội thất, như ngoài đời. Mỗi ô kính lệch nhẹ để ảnh phản chiếu không phẳng lì.
2. **Đèn văn phòng:** màng đèn trần, nhiệt độ màu 3.000–5.000 K, tỉ lệ phòng sáng đèn theo giờ, rèm đa dạng.
   Bỏ kiểu "thẻ trắng" đồng loạt.
3. **Cửa hàng tầng trệt:** bỏ màu kệ ngẫu nhiên, thay bằng nội thất sáng có chiều sâu, kệ trung tính, bảng hiệu
   trong cửa hàng.
4. **Vạch qua đường kiểu Nhật**, vạch dừng, mòn theo vệt bánh xe.
5. **Bê tông và kim loại:** vệt nước mưa dưới bậu cửa, mòn cạnh, xước kim loại.
6. **Material Instance** cho từng kiểu nhà để chỉnh trong Editor mà không phải sửa shader.

### Giai đoạn 4: Môi trường (ưu tiên cao nhất: toà nhà)
1. **Tách mesh theo từng toà nhà** (hoặc cụm nhỏ) thay vì một mesh cho cả ô 250 m. Lumen sẽ có surface cache
   riêng cho từng nhà nên GI, phản chiếu và cull tốt hơn. File: `build_tiles.py`, `tokyo_import.py`.
2. **Cửa sổ có hình học thật** cho các nhà trong vùng chơi:
   - lõm vào tường 15–25 cm, có khung, bậu, đố;
   - toà văn phòng dùng curtain wall với đố dọc nhô ra, tấm spandrel giữa các tầng;
   - shader giữ phần nội thất phía sau kính.

   Ước tính thêm khoảng 4–8 triệu tam giác, Nanite xử lý được. Nhà ngoài vùng chơi vẫn dùng shader.
3. **Chi tiết mặt tiền:** cục nóng máy lạnh treo tường, ống nước, cầu thang thoát hiểm, mái che cửa hàng, biển hộp đèn.
   Tăng mật độ biển và màn hình quanh Scramble.
4. **Vỉa hè và đường:** cọc chắn, biển tên phố, bãi xe đạp.

### Giai đoạn 5: Hậu kỳ "giống ảnh chụp"
- Phơi sáng theo thời điểm, dải hẹp: ban ngày EV 13–15, đêm EV 3–6.
- Tắt quang sai màu, hạt phim, lens flare. Giảm vignette, motion blur.
- DoF tắt mặc định, bật bằng phím khi chụp ảnh.
- Cân bằng trắng theo thời điểm, tonemapper mặc định của UE (ACES), độ tương phản và bão hòa trung tính.

### Giai đoạn 6: Tối ưu và các mức chất lượng
- Thêm `Config/DefaultScalability.ini` với 5 mức Cinematic / Ultra / High / Medium / Low. Mỗi mức đặt riêng:
  Lumen HW RT và hit lighting, độ phân giải VSM, sương mù thể tích, screen percentage, số đèn thật, tầm nhìn.
- Bỏ `r.ScreenPercentage=67` cố định.
- Menu chọn mức chất lượng trong game. Tự chạy benchmark phần cứng lần đầu mở game.
- Shader mặt tiền có nhánh rẻ cho nhà ở xa.

### Giai đoạn 7: Kiểm tra
- **Tôi tự kiểm được:** biên dịch thử HLSL bằng glslang, chạy script Python trên môi trường giả lập Unreal,
  kiểm tra hình học bằng `check_mesh.py` và gltf-validator.
- **Bạn phải làm trên máy:** build C++, chạy `tokyo_import.py --reimport`, xem log, đo `stat unit` / `stat gpu`,
  chụp ảnh ở cùng các vị trí để so trước và sau.

---

## 10. Cần bạn quyết định trước Giai đoạn 2

1. **Người đi bộ (NPC):** yêu cầu ban đầu là *không có NPC*, nhưng yêu cầu mới có mục "Pedestrian NPCs" và ảnh mẫu
   rất đông người. Bạn muốn:
   - giữ không có người (như hiện tại), hay
   - thêm đám đông đi bộ đơn giản ở Scramble? Cần mô hình người, ví dụ Mannequin của Epic hoặc gói miễn phí trên Fab.
     Việc này nặng và làm sau Giai đoạn 4.
2. **Mở game lúc nào:** ban ngày như ảnh mẫu, hay giờ xanh như trước? Cả hai đều chuyển được trong game.
3. **Card màn hình của máy mới** (Task Manager → Performance → GPU), để chọn mức chất lượng mặc định.

---

## 11. Giới hạn, nói thẳng

- Tôi không chạy được Unreal trong môi trường này. Mọi thay đổi C++ chỉ được rà soát bằng mắt, chưa biên dịch.
  Bạn build xong mới biết chắc. Script Python và HLSL thì tôi kiểm được bằng công cụ.
- "Giống ảnh chụp thật" phụ thuộc nhiều vào asset scan (người, xe, đồ vật). Dự án hiện tự dựng mọi thứ bằng code từ
  dữ liệu OSM, nên sẽ tiến gần ảnh thật hơn nhiều, nhưng không thể y hệt ảnh chụp.
- Không dùng thương hiệu, logo thật. Màn hình và biển hiệu vẫn là nội dung hư cấu.
