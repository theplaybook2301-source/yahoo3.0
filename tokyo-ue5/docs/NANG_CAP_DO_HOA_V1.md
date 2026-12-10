# Shibuya Photorealism Update V1.0: đã làm gì, kiểm chứng tới đâu, bạn cần làm gì

Tài liệu này nối tiếp `KIEM_TRA_DO_HOA.md` (Giai đoạn 1, kiểm tra hiện trạng). Ở đây ghi lại các thay đổi của
Giai đoạn 2–7: từng file đã sửa, sửa gì, vì sao, hình ảnh tốt lên ở đâu, và việc nào cần bạn làm trong Editor.
Giai đoạn sau (phố Center Gai dựng theo ảnh thật) ghi trong [`CENTER_GAI.md`](CENTER_GAI.md).

## 0. Nói thẳng trước: phần nào đã kiểm chứng, phần nào chưa

| Hạng mục | Trạng thái |
|---|---|
| Script Python sinh dữ liệu (`build_tiles.py`, `make_props.py`, `facade_details.py`) | **Đã chạy thật.** Ra 36 ô `.glb`, 12 mô-đun mặt tiền, 157.480 instance |
| Kiểm tra mesh (`check_mesh.py`) | **Đã chạy:** `KET QUA: OK`, 902.477 tam giác ở 36 ô |
| 12 mô-đun mặt tiền | **Đã kiểm tra bằng script:** 0 tam giác lật, khung bao đúng kích thước |
| HLSL của các vật liệu trong `tokyo_import.py` | **Đã kiểm tra bằng bộ giả lập** (Python giả lập API `unreal`, biên dịch thử HLSL): 29 vật liệu, 0 lỗi. Chưa qua trình biên dịch vật liệu của Unreal |
| Mã C++ (`TokyoFacadeDetail`, `TokyoGraphics`, `TokyoDayNight`, …) | **Chưa biên dịch.** Phiên làm việc này không có Unreal Engine và không truy cập được máy của bạn. Các lệnh API dùng y như các class đã build được trong dự án (`TokyoStreetDressing`), nhưng bạn vẫn phải build |
| Ảnh trước/sau | **Ảnh từ trình xem thử three.js**, dựng trên đúng các file `.glb` và dữ liệu instance mà Unreal đọc. **Không phải ảnh chụp từ Unreal**: ánh sáng, Lumen, vật liệu chỉ là bản mô phỏng gần đúng |
| FPS trong Unreal | **Chưa đo.** Số liệu hiệu năng ở mục 5 là số đếm (instance, tam giác), không phải thời gian khung hình |

## 1. Các commit

| Commit | Giai đoạn | Nội dung |
|---|---|---|
| `d19e718` | 2, 5, 6 | Một DirectionalLight duy nhất, preset giờ (phím N), hậu kỳ kiểu ảnh chụp, 5 mức chất lượng (phím G) |
| `ced233f` | 3 | Vật liệu: kính theo từng nhà, hốc cửa sổ parallax, đèn văn phòng đa dạng, kim loại trầy, vạch qua đường mòn |
| `466f6b9` | 4 | Chi tiết mặt tiền bằng hình học thật (instancing), vạch dừng kiểu Nhật, tháp cao thành tường kính |
| (commit này) | 7 | Tài liệu, ảnh so sánh, README, gói zip |

## 2. Từng file đã sửa

### Giai đoạn 2: Ánh sáng (commit `d19e718`)

**`Source/TokyoTrip/TokyoDayNight.h`, `TokyoDayNight.cpp`**
- Sửa gì: chỉ điều khiển **một** DirectionalLight. Ban ngày là mặt trời, ban đêm cùng đèn đó thành mặt trăng.
  Hướng chỉ được đổi khi cường độ bằng 0, nên không bị giật. Bỏ component `MoonLight` thứ hai.
  Thêm preset giờ `ETokyoTimePreset`: Ngày (13:00), Chiều vàng (mặt trời cao 6°), Giờ xanh (−3,5°), Đêm (21:30).
  *(Từ phần dựng tiếp của Center Gai, preset Ngày mặc định là 10:30 ngày 19/7. Xem `CENTER_GAI.md` mục 10.)*
  Phím N đổi preset. Mỗi preset có khoảng phơi sáng EV100, bloom và nhiệt độ màu riêng.
- Vì sao: hai DirectionalLight cùng bật gây cảnh báo *"Multiple directional lights are competing…"*. Khi đó Unreal
  chỉ cho một đèn đổ bóng VSM và tán xạ khí quyển, đèn còn lại làm sai màu bầu trời.
- Hình ảnh: bầu trời và bóng đổ chỉ do một nguồn quyết định, nên không còn bóng kép và màu trời đúng.
  Mặc định mở màn ban ngày, giống ảnh Shibuya thật.
- Editor: không cần làm gì. `tokyo_import.py` đặt `forward_shading_priority = 10` cho đèn mặt trời.
  Nếu level của bạn có DirectionalLight tự thêm tay, hãy xóa nó.

**`Source/TokyoTrip/TokyoGraphics.h`, `TokyoGraphics.cpp`** (mới)
- Sửa gì: 5 mức chất lượng: Thấp, Trung bình, Cao, Rất cao, Điện ảnh. Mỗi mức gồm Scalability 0–4 của Unreal, cộng thêm:
  - độ phân giải vẽ theo chiều cao màn hình (720/900/1080/1440/2160 px), rồi TSR phóng lên;
  - chất lượng Lumen trong Post Process. Từ mức Rất cao, phản chiếu dùng hit lighting.
  Lần đầu chạy bản game, Unreal tự đo phần cứng (benchmark) để chọn mức. Phím G đổi mức. Mức đã chọn lưu trong `GameUserSettings.ini`.
  Các trường Lumen được đặt qua reflection, nên bản UE nào thiếu trường thì chỉ ghi log, không lỗi biên dịch.
- Vì sao: trước đây `DefaultEngine.ini` khóa cứng `r.ScreenPercentage=67` và pool texture 3 GB cho RTX 3070 Ti.
  Máy khác không chỉnh được.
- Hình ảnh: máy mạnh dùng Điện ảnh (gần đủ độ phân giải, Lumen 2.0). Máy yếu vẫn chạy được.
- Editor: không cần làm gì.

**`Source/TokyoTrip/TokyoCharacter.h`, `TokyoCharacter.cpp`, `TokyoPlayerController.cpp`, `TokyoHUD.cpp`**
- Sửa gì: thêm hành động N (preset giờ) và G (chất lượng) vào Enhanced Input tạo bằng code, hiện thông báo khi đổi
  mức, thêm dòng trợ giúp trên HUD. Độ sâu trường ảnh chỉ bật trong khung chụp ảnh (phím P).
- Vì sao: để đổi giờ và chất lượng ngay trong game.
- Gameplay cũ giữ nguyên: mọi phím cũ không đổi.

**`Config/DefaultEngine.ini`**
- Sửa gì: bỏ các dòng cứng `r.ScreenPercentage`, `r.Streaming.PoolSize`, `r.VolumetricFog.GridPixelSize/GridSizeZ`,
  `r.Tonemapper.Sharpen` khỏi `[SystemSettings]`.
- Vì sao: `[SystemSettings]` được ưu tiên hơn Scalability, nên các dòng đó khóa mọi mức chất lượng vào một giá trị.
- Editor: không cần làm gì.

**`Config/DefaultScalability.ini`** (mới)
- Sửa gì: pool texture 600/1000/1500/2500/3500 MB theo mức, có `LimitPoolSizeToVRAM=1`. Độ làm nét sau TSR từ 0,8 (Thấp) đến 0,2 (Điện ảnh).
- Editor: không cần làm gì.

**`TokyoTrip.uproject`**: `EngineAssociation` từ 5.7 thành 5.8, khớp với engine của bạn.

### Giai đoạn 5: Hậu kỳ (commit `d19e718`, trong `Content/Python/tokyo_import.py`)

- Sửa gì: bỏ quang sai màu, hạt phim và lens flare giả. Vignette giảm từ 0,32 xuống 0,18, motion blur từ 0,35 xuống 0,2.
  Tonemapper Filmic mặc định của UE5, không pha màu xanh-cam kiểu phim. Phơi sáng tự động trong khoảng EV100 hẹp
  (ban ngày 9–15,5). Local exposure nhẹ, như chế độ HDR của điện thoại.
  Mặt trời 110.000 lux (ngoài khí quyển). Mở màn ban ngày.
- Vì sao: ảnh tham chiếu là ảnh chụp bằng máy ảnh hoặc điện thoại, không phải phim điện ảnh. Hạt phim và quang sai làm ảnh "game hóa".
- Editor: chạy lại `tokyo_import.py` (xem mục 6). Post Process Volume được đặt lại.

### Giai đoạn 3: Vật liệu (commit `ced233f`, trong `Content/Python/tokyo_import.py`)

- **`M_TokyoFacade`:**
  - Kính theo từng nhà: hệ số phản xạ F0 từ 0,045 đến 0,30; kính phản quang có phản chiếu kiểu kim loại.
  - Hốc cửa sổ có chiều sâu bằng parallax, cạnh hốc được chiếu sáng.
  - Đèn từng phòng có nhiệt độ màu và độ sáng khác nhau. Ánh sáng ban ngày giảm dần vào sâu trong phòng.
  - Hàng hóa trong shop giảm bão hòa màu. Có vệt mưa chảy dưới bậu cửa.
  - Ở xa, vật liệu bỏ qua interior mapping để nhẹ hơn.
  - Commit `466f6b9` sửa thêm một lỗi: hạt giống ngẫu nhiên của mỗi nhà được làm tròn về 1/255. Trước đó, sai số nội suy làm cửa sổ lấp lánh từng điểm ảnh.
- **`M_TokyoMetal`:** thêm vết trầy. **`M_TokyoMarking`:** vạch qua đường mòn đúng chỗ vệt bánh xe của từng làn.
- Vì sao: ở bản cũ, mọi tòa nhà dùng cùng một loại kính và cửa sổ phẳng như sơn.
- Editor: chạy lại `tokyo_import.py`.
- Nói rõ: nội thất văn phòng nhìn qua kính (sàn, trần, cột, đèn, vách, đồ đạc) **vẫn là shader** (interior mapping),
  không phải hình học 3D. Cách này rẻ, đúng phối cảnh và đủ cho 2.000 tòa nhà.

### Giai đoạn 4: Hình học mặt tiền (commit `466f6b9`)

**`Tools/facade_details.py`** (mới)
- Sửa gì: sinh vị trí các mô-đun hình học cho từng mặt tường. Lưới cửa sổ được tính lại giống hệt shader `M_TokyoFacade`
  (bước, tỉ lệ rộng, cao, tầng shop), nên khung nhôm nằm khít quanh cửa sổ do shader vẽ.
  Các mô-đun được đặt theo kiểu nhà:
  - Văn phòng có cửa sổ đục lỗ (kiểu 3/6/7): khung nhôm hoặc bê tông, bậu cửa, 35% số nhà có thêm gờ che nắng.
  - Tường kính (kiểu 4): nẹp đố kính mỗi 1,5 m, lam đứng, dải spandrel mỗi tầng.
  - Nhà ở (kiểu 0–2): cục nóng máy lạnh có giá đỡ, chụp thông gió, ống thoát nước mưa ở góc nhà.
  - Mặt tiền shop nhìn ra đường: đố kính, thanh đầu. Có mái hiên vải theo ô 7 m, hoặc mái che kim loại liền với kiểu 4/6.
  - Mái che lối vào: 157 cái, cho nhà ga và văn phòng từ 5 tầng.
  Không đặt gì lên tường chung với nhà bên cạnh (kiểm tra bằng tia dò ra ngoài 0,08–0,6 m).
- Vì sao: yêu cầu "kiến trúc thật, không giả bằng vật liệu".
- Hình ảnh: mặt tiền có bóng đổ và đường viền thật quanh cửa sổ. Tường nhà ở có máy lạnh, ống, chụp gió như phố Tokyo.

**`Tools/build_tiles.py`**
- Sửa gì:
  - Phần tháp (`building:part`) kế thừa kiểu mặt tiền của nhà mẹ. Phần cao từ 45 m thành tường kính, không còn trát vữa.
  - Vạch qua đường mang khoảng cách tới tim đường (dùng cho vệt mòn bánh xe).
  - Thêm 56 vạch dừng cách vạch qua đường 2 m, theo luật xe đi bên trái.
  - Ghi `shibuya_facade.json` và `.bin`.
- Editor: không cần làm gì. Dữ liệu đã dựng sẵn và nằm trong gói.

**`Tools/make_props.py`**
- Sửa gì: sinh 12 mô-đun `.glb` vào `MapData/Facade/` (xem mục 3). Toàn bộ là hình học thật, mặt sau không có (sát tường).
- Editor: không cần làm gì.

**`Source/TokyoTrip/TokyoFacadeDetail.h`, `TokyoFacadeDetail.cpp`** (mới)
- Sửa gì: actor `ATokyoFacadeDetail` đọc `Content/MapData/shibuya_facade.json` và `.bin`, rồi tạo một
  `UInstancedStaticMeshComponent` cho mỗi loại mô-đun (mesh Nanite, không va chạm). Khoảng cách ẩn (cull distance)
  nhân theo mức chất lượng: 0,45 / 0,65 / 0,85 / 1,0 / 1,4. Ở mức Thấp và Trung bình, chi tiết nhỏ (máy lạnh, ống,
  chụp gió) không đổ bóng. Có nút *Rebuild* trong bảng Details. Dữ liệu được dựng lại khi mở level và khi bấm Play.
- Vì sao: 157.480 chi tiết mà tách thành actor riêng thì không chạy nổi. Dùng instancing, mỗi loại chỉ là một component.
- Gameplay: không có va chạm, nên không cản đường đi, cửa vào nhà hay xe.

**`Source/TokyoTrip/TokyoGraphics.cpp`**: khi đổi mức chất lượng (phím G), gọi `ApplyQuality` của mọi `ATokyoFacadeDetail`.

**`Content/Python/tokyo_import.py`**
- Sửa gì:
  - Nhập 12 mô-đun từ `MapData/Facade` vào `/Game/Tokyo/Facade/` (Nanite, không va chạm).
  - Thêm vật liệu `M_TokyoAwning`: vải mái hiên, màu theo instance, bẩn, ướt khi mưa.
  - Bật cờ dùng cho instanced và Nanite trên `M_TokyoConcrete` và `M_TokyoMetal`.
  - Đặt actor `TokyoFacadeDetail` vào level và gán mesh.
- Editor: chạy `py tokyo_import.py --reimport` (mục 6).

**Dữ liệu đã sinh (có sẵn trong gói):** `MapData/Facade/*.glb` (12 file), `MapData/Tiles/*.glb` (dựng lại),
`Content/MapData/shibuya_facade.json` và `shibuya_facade.bin` (5,0 MB), `Content/MapData/shibuya_world.json`.

## 3. Mô-đun mặt tiền mới

| Mô-đun | Là gì | Tam giác | Số instance | Ẩn sau (mức Rất cao) |
|---|---|---|---|---|
| `Facade_Win3_Dark` / `_Silver` | khung nhôm cửa sổ văn phòng + bậu (tối / bạc) | 46 | 40.055 / 33.003 | 350 m |
| `Facade_Win6_Dark` / `_Silver` | khung sâu 22 cm có đố giữa và đố ngang | 48 | 407 / 151 | 450 m |
| `Facade_Win7` | khung bê tông dày 20 cm | 40 | 202 | 450 m |
| `Facade_Bar_Dark` / `_Silver` / `_White` | thanh dùng chung: nẹp đố kính, lam, spandrel, đố shop, mái che kim loại, mái che lối vào | 10 | 13.455 / 12.840 / 775 | 800 m |
| `Facade_AC` | cục nóng máy lạnh có lưới quạt và giá đỡ | 176 | 15.695 | 140 m |
| `Facade_Pipe` | ống thoát nước mưa, đoạn 3 m có đai giữ | 50 | 19.178 | 160 m |
| `Facade_Vent` | chụp thông gió | 12 | 20.686 | 90 m |
| `Facade_Awning` | mái hiên vải cửa hàng | 12 | 1.033 | 300 m |
| **Tổng** | | | **157.480** | |

## 4. Ảnh trước/sau (trình xem thử three.js, cùng góc máy)

Đây **không phải ảnh Unreal**. Trình xem thử đọc đúng các file `.glb` và dữ liệu instance mà Unreal đọc. Vật liệu mặt tiền
được chuyển gần đúng từ shader `M_TokyoFacade`. Ánh sáng chỉ là mặt trời, bầu trời gradient và tone mapping ACES, không có Lumen.
Ảnh dùng để kiểm tra hình học có nằm đúng chỗ không, không dùng để đánh giá chất lượng ánh sáng cuối cùng.

| Ảnh | Thấy gì ở bản "sau" |
|---|---|
| ![](anh/so_sanh_1_scramble.jpg) | tòa nhà phía ga có khung cửa sổ sâu, đố giữa và đố ngang; tháp kính có nẹp đố nổi |
| ![](anh/so_sanh_2_thap_chan.jpg) | tháp cao có lưới nẹp đố kính 1,5 m thay cho mặt kính phẳng |
| ![](anh/so_sanh_3_van_phong.jpg) | kiốt có đố kính shop; tòa văn phòng bên phải có khung nhôm |
| ![](anh/so_sanh_4_nha_o_maylanh.jpg) | nhà ở có cục nóng máy lạnh, chụp thông gió, ống thoát nước |
| ![](anh/so_sanh_5_pho_cua_hang.jpg) | mái hiên đỏ trên dãy shop bên trái, đố kính shop và nẹp đố nổi trên tòa kính bên phải, máy lạnh trên tường xa |
| ![](anh/so_sanh_6_tren_cao.jpg) | nhìn từ trên cao: tháp kính có lưới đố, các tòa văn phòng có khung cửa |

## 5. Hiệu năng (số đếm, chưa đo FPS)

- 36 ô bản đồ: 902.477 tam giác (Nanite).
- Chi tiết mặt tiền: 157.480 instance trong 12 component (một component cho mỗi mesh).
  Nếu vẽ tất cả cùng lúc thì là 7,65 triệu tam giác. Thực tế không như vậy:
  - Nanite chỉ vẽ cụm tam giác cần cho độ phân giải màn hình.
  - Mỗi loại bị ẩn sau 90–800 m (bảng trên), khoảng này nhân 0,45 ở mức Thấp.
  - Chi tiết nhỏ không đổ bóng ở mức Thấp và Trung bình.
- Dữ liệu instance: 5,0 MB trên đĩa, đọc một lần khi mở level.
- Không thêm đèn động nào. Đèn nhân tạo cũ (đèn đường, màn hình LED, biển hiệu) giữ nguyên.
- Cách đo khi bạn đã build: trong game gõ `stat unit` và `stat gpu` vào console (phím `~`). So sánh FPS ở cùng một chỗ
  khi bật và khi ẩn actor `TokyoFacadeDetail` (Details → *Actor Hidden In Game*).

## 6. Việc bạn cần làm trong Editor (theo thứ tự)

1. **Sao lưu trước.** Đóng Editor. Chép nguyên thư mục `F:\TokyoTrip-UE5-starter` sang chỗ khác,
   ví dụ `F:\TokyoTrip-UE5-starter_backup`. Sau đó mới giải nén gói mới đè lên.
   Nếu muốn có ảnh trước/sau thật trong Unreal, hãy chụp ở bản sao lưu trước (bước 7).
2. **Build C++.** Có class mới (`ATokyoFacadeDetail`), nên **không dùng Live Coding**: Live Coding không thêm được UCLASS mới.
   Nhấp phải vào `TokyoTrip.uproject` → *Generate Visual Studio project files*. Mở `TokyoTrip.sln`, chọn
   **Development Editor / Win64**, rồi Build. Nếu có lỗi, cửa sổ Error List sẽ chỉ đúng file và dòng. Hãy gửi tôi nguyên văn lỗi.
3. **Nhập lại.** Mở Editor → *Window → Output Log*. Để ô lệnh ở chế độ **Cmd** và gõ:
   ```
   py tokyo_import.py --reimport
   ```
   Lần này script sẽ:
   - nhập lại 36 ô (đã có vạch dừng, tháp đổi kiểu);
   - nhập 12 mô-đun vào `/Game/Tokyo/Facade/`;
   - tạo `M_TokyoAwning`, cập nhật các vật liệu;
   - đặt `TokyoFacadeDetail` và lưu level.
   Lần đầu mất vài phút để build Nanite và biên dịch shader.
4. **Kiểm tra.**
   - Trong Output Log có dòng `Chi tiet mat tien: 157480 mo-dun, 12 loai mesh (thieu 0)`.
   - Nếu dòng đó báo `thieu` lớn hơn 0: chọn `TokyoFacadeDetail` trong Outliner, kiểm tra mục *Module Meshes*
     có đủ 12 mesh trong `/Game/Tokyo/Facade/`, rồi bấm *Rebuild*.
   - Output Log không được còn cảnh báo *Multiple directional lights*. Nếu vẫn còn, level có một DirectionalLight
     thêm tay ngoài đèn do script đặt (tag `TokyoImport`). Hãy xóa đèn đó.
5. **Chơi thử.** Bấm Play. Phím N: ngày / chiều vàng / giờ xanh / đêm. G: chất lượng. R: thời tiết. P: chụp ảnh.
   Gameplay cũ (mua bán, vào nhà, xe, karaoke, con dấu) không đổi.
6. **Muốn tắt chi tiết mặt tiền:** chọn `TokyoFacadeDetail` → tick *Actor Hidden In Game*, hoặc xóa actor.
   Chạy lại `tokyo_import.py` sẽ đặt lại actor này.
7. **Chụp ảnh cùng góc máy trong Unreal.** Kéo một *Camera Actor* vào level (*Place Actors → All Classes → Camera Actor*).
   Nhập Location, Rotation và Field of View theo bảng dưới. Nhấp phải vào camera → *Pilot*.
   Trong ô lệnh gõ `HighResShot 1920x1080`. Ảnh nằm trong `Saved/Screenshots/`.
   Làm như vậy ở bản sao lưu (trước) và bản mới (sau).

   | Góc | Location X, Y, Z (cm) | Pitch | Yaw | FOV ngang |
   |---|---|---|---|---|
   | 1 Scramble | 3500, 2500, 170 | 14,2 | 40,7 | 97 |
   | 2 Chân tháp | 9200, 8600, 170 | 26,1 | 36,7 | 104 |
   | 3 Văn phòng | −1920, 3440, 170 | 14,8 | −133,5 | 94 |
   | 4 Nhà ở, máy lạnh | −2740, 10670, 170 | 21,2 | −55,5 | 94 |
   | 5 Phố cửa hàng | −2550, −2900, 170 | 14,4 | −103,5 | 97 |
   | 6 Trên cao | −12000, −12000, 14000 | −15,5 | 41,6 | 86 |

   Roll = 0. Trong Unreal, mặt trời theo preset giờ của `TokyoDayNight`, không giống mặt trời của trình xem thử.
8. **(Không khuyến nghị lúc này) World Partition / HLOD.** Level hiện là level thường, gồm 36 ô Nanite và actor
   instancing có khoảng cách ẩn. Chuyển sang World Partition sẽ thay cách `tokyo_import.py` xóa rồi đặt lại actor
   (tag `TokyoImport`). Khi đó chạy lại script có thể đặt trùng actor. Chỉ nên làm khi đo FPS thấy cần, và sau khi đã sao lưu.

## 7. Chưa làm (và lý do)

- **NPC người đi bộ:** hoãn theo yêu cầu của bạn ("chưa cần NPC vội").
- **Xe chạy tự động, giao thông:** chưa làm. Hiện chỉ có xe buýt đỗ và xe bạn lái được.
- **Hốc tường thật** (cửa sổ lõm vào tường bằng hình học): chưa làm. Hiện dùng hốc parallax trong shader cộng khung nổi thật.
  Muốn lõm thật phải cắt lỗ trong mesh tường của 2.000 tòa nhà, làm số tam giác của ô tăng nhiều lần.
- **Cầu thang thoát hiểm, dây cáp trên mặt tiền, thiết bị mái mới:** chưa làm ở bản này. Máy lạnh và bồn nước trên mái
  thì đã có từ trước, trong đồ vật phố.
- **Tách mesh theo từng tòa, HLOD:** chưa làm (xem bước 8).
- **Nội thất 3D thấy qua cửa kính:** vẫn là shader interior mapping (xem Giai đoạn 3).
- **Ảnh và FPS trong Unreal:** cần bạn build và chụp (bước 7). Tôi không có cách chạy Unreal từ phiên này.
