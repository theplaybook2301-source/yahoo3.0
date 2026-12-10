# Phố Center Gai (渋谷センター街): dựng lại theo ảnh chụp thật

Giai đoạn này chọn **một con phố** của Shibuya và dựng lại nó theo ảnh chụp ngoài đời: **Center Gai**,
phố đi bộ bắt đầu ngay cạnh giao lộ Scramble, giữa tòa QFRONT và tòa đối diện.

## 0. Nói thẳng trước: phần nào đã kiểm chứng, phần nào chưa

**Đã kiểm chứng:**

- 36 ô `.glb` qua `check_mesh.py` và gltf-validator chính thức của Khronos: 0 lỗi, 0 cảnh báo.
- Chỉ **2 ô** chạm phố thay đổi: `T_01_02` và `T_02_02`. 34 ô còn lại giống hệt từng byte so với trước.
- Trong `shibuya_world.json`, mọi phần tử thay đổi đều nằm trong khung Center Gai:
  - cửa, đèn và dấu #3;
  - 5 đèn chung và 1 máy bán nước bị bỏ, vì chúng nằm giữa lòng phố mới (đã kiểm tra từng điểm).
- Ảnh so sánh cùng góc máy với ảnh thật (mục 7).

**Chưa kiểm chứng:**

- **C++ chưa được biên dịch**: có sửa `TokyoCity.cpp`, không thêm class mới.
- **`tokyo_import.py` chưa chạy trong Editor thật.**
- **Ảnh so sánh là trình xem thử three.js, không phải ảnh chụp từ Unreal.** Trình xem thử không có Lumen, không có bloom,
  và bầu trời của nó khác. Vì vậy chỉ nên dùng ảnh để xem **bố cục, hình khối, màu nền**, không dùng để đánh giá ánh sáng cuối cùng.

> Phần dựng tiếp theo (mặt tiền tầng trệt, cột điện, biển báo, tòa sách, tương tác, chất liệu phong hóa, nắng hè)
> nằm ở **mục 10**.

## 1. Vì sao chọn Center Gai

- **Gần chỗ bắt đầu chơi.** Từ tượng Hachikō đi qua Scramble là tới, nên đây là con phố đầu tiên người chơi dễ đi vào.
- **Có nhiều ảnh thật cùng góc.** Có ảnh CC0 chụp năm 2020, lúc phố vắng, nên thấy rõ mặt đường, cổng, cột đèn và biển hiệu.
- **Có dấu hiệu nhận dạng rõ, dựng được bằng hình học:**
  - cổng vòm hai tay cong;
  - cột đèn chùm bóng cầu;
  - dải gạch xương cá ở giữa phố;
  - biển dọc dày đặc trên các tầng.

## 2. Ảnh thật dùng để đối chiếu

Ảnh thật **chỉ dùng để so sánh và đo màu**. Không ảnh nào được đưa vào game. Trong `docs/anh/` chỉ có ảnh CC0;
các ảnh khác chỉ ghi đường dẫn.

| Ảnh (Wikimedia Commons) | Tác giả | Giấy phép | Dùng để |
|---|---|---|---|
| [Shibuya Center-Gai entrance 2020-04-19](https://commons.wikimedia.org/wiki/File:Shibuya_Center-Gai_entrance_2020-04-19.jpg) | Asanagi | CC0 | cổng vòm, lối vào, bảng quảng cáo; ảnh so sánh 1 |
| [Shibuya Center-Gai 2020-04-19](https://commons.wikimedia.org/wiki/File:Shibuya_Center-Gai_2020-04-19.jpg) | Asanagi | CC0 | mặt lát, cột đèn, rãnh nước; ảnh so sánh 2; đo màu |
| [Shibuya Center-Gai 2020-05-10](https://commons.wikimedia.org/wiki/File:Shibuya_Center-Gai_2020-05-10.jpg) | Asanagi | CC0 | mặt lát đoạn giữa, đo màu |
| [Shibuya Center-gai at night 201704](https://commons.wikimedia.org/wiki/File:Shibuya_Center-gai_at_night_201704.jpg) | ITA-ATU | CC BY-SA 4.0 | đèn ban đêm (chỉ ghi đường dẫn) |
| [Shibuya Center Gai (53330139827)](https://commons.wikimedia.org/wiki/File:Shibuya_Center_Gai_(53330139827).jpg) | Dick Thomas Johnson | CC BY 2.0 | cổng ban đêm, chữ LED trên tay cổng |
| [Shibuya Center Gai (32443808275)](https://commons.wikimedia.org/wiki/File:Shibuya_Center_Gai_(32443808275).jpg) | Dick Thomas Johnson | CC BY 2.0 | biển dọc, cột đèn |
| [Shibuya Center Gai on a rainy afternoon](https://commons.wikimedia.org/wiki/File:Shibuya_Center_Gai_on_a_rainy_afternoon.jpg) | Benlisquare | CC BY-SA 4.0 | mặt lát khi ướt |
| [Shibuya Center-Gai](https://commons.wikimedia.org/wiki/File:Shibuya_Center-Gai.jpg) | DeepSkyBlue | CC BY-SA 3.0 | biển hiệu, độ dày đặc |

Biển hiệu và quảng cáo trong ảnh thật là nhãn hiệu của chủ sở hữu tương ứng. **Game không chép lại chúng**: mọi chữ trên
biển là chữ Nhật chung chung (牛丼, クレープ, お好み焼, もつ鍋, 餃子, 整体, そば, ドラッグ, セール開催中…).
Chỉ giữ tên địa danh: 渋谷センター街, バスケットボールストリート.

## 3. Đọc từ ảnh, dựng trong game

| Ngoài đời (theo ảnh) | Trong game | Số đo |
|---|---|---|
| Mặt phố phẳng từ tường sang tường, không vỉa hè, không bó vỉa | Mặt lát ở cao độ 0, sát chân tường. Chỉ có bó vỉa ở chỗ mặt phố gặp vỉa hè cao 15 cm của phố khác | tường cách trục 4,5–6,5 m |
| Dải giữa lát gạch nung xếp xương cá, nâu đỏ xen xám, tối hơn hai bên | Vật liệu `M_TokyoCGBrick`, texture quét [Herringbone Pavement](https://polyhaven.com/a/herringbone_pavement) | rộng 5,6 m (±2,8 m quanh trục) |
| Viền đá trắng hai bên dải giữa | Dải đá, vật liệu bó vỉa | 0,30 m |
| Hai bên lát gạch chữ nhật xám be sáng | `M_TokyoCGPaver`, texture quét [Pavement 04](https://polyhaven.com/a/pavement_04) | phần còn lại tới tường |
| Hướng gạch chạy theo phố, kể cả khúc cong | Toạ độ texture xoay theo từng đoạn trục phố (cắt chéo ở chỗ gấp khúc) | |
| Cổng vòm ở đầu phố: 2 cột trắng, tay ống cong vào trong, chữ dọc theo tay, dải LED, băng rôn ở giữa | Cổng dựng bằng hình học trong ô bản đồ. Chữ 渋谷センター街 sáng về đêm, có LED, băng rôn hai mặt, hộp đèn trên cột | đặt ở s = 50 m, 10 m sau góc QFRONT; tay ống đường kính 0,9 m, đỉnh cao khoảng 8,8 m; băng rôn tối đa 6,4 × 1,6 m |
| Cột đèn xám: đai xanh lá, băng rôn quấn cột, hộp biển tên phố, chùm 4 bóng cầu và 1 bóng đỉnh | 13 cột, so le hai bên, cách nhau khoảng 19 m, đứng cách tường 0,8–1,3 m | cao 6,35 m; bóng ở 6,45 m và 6,95 m; biển tên 1,5 × 0,38 m |
| Biển dọc dày đặc trên các tầng, biển ngang ở tầng trệt | 52 biển dọc, 34 biển ngang tầng trệt, 49 biển tường, 23 đèn pha chiếu biển | biển dọc rộng 0,78 m, bắt đầu từ 3,3 m |
| Bảng quảng cáo lớn ảnh đen trắng trên tòa đối diện QFRONT, biển ngang lớn bên dưới | Bảng dọc ảnh đen trắng hư cấu kèm biển ngang. Thêm 1 bảng nữa ở đoạn giữa phố | |
| Rãnh thoát nước nắp sắt dọc mép dải giữa | 20 nắp rãnh, cách nhau 12 m, so le | |
| Dây điện băng qua phố | 7 nhịp dây võng | cao tối đa 10,5 m |
| Ban đêm: bóng cầu, biển tên, chữ trên cổng và LED sáng; đai xanh và băng rôn không sáng | Kênh UV1 của vật liệu biển chia 3 chế độ: biển thường; chỉ sáng về đêm; không bao giờ sáng | |

**Phạm vi trên bản đồ:**

- Đường OSM tên `渋谷センター街` dài 393,8 m sau khi gộp các đoạn.
- Phần dựng lại là đoạn **s = 40–298 m**, tức 258 m tính từ giao lộ. Đó là đoạn OSM ghi lát đá (`surface=paving_stones`).
- Đoạn nhựa đường phía sau giữ nguyên như cũ.
- Mặt phố rộng 2.892 m², trong đó gạch xương cá chiếm 1.422 m².

## 4. Hiệu chỉnh màu theo ảnh

Màu được đo trên hai ảnh CC0, ở vùng nắng và vùng bóng râm riêng.

**Kết quả đo:**

- Dải xương cá có độ sáng khoảng **0,5 lần** hai dải bên.
- Dải xương cá có màu ấm: tỉ lệ đỏ/xanh lá (r/g) khoảng **1,2**.

**Cách khớp vào game:**

- Độ sáng trung bình (albedo) của texture: xương cá 0,150, gạch bên 0,289. Tỉ lệ là 0,52.
- Hệ số màu (tint) trong vật liệu:
  - `M_TokyoCGBrick`: (1,28; 1,16; 1,18);
  - `M_TokyoCGPaver`: (1,32; 1,24; 1,16).
- Hai texture quét đều của Poly Haven, CC0. Nguồn và tác giả ghi trong `MapData/Textures/sources.json`:
  Charlotte Baglioni (Herringbone Pavement), Jan Burghardt (Pavement 04).

## 5. File đã sửa

| File | Thay đổi |
|---|---|
| `Tools/center_gai.py` (mới) | Mọi thứ của Center Gai: gộp đường OSM, cắt mặt phố từ tường sang tường, ba dải lát, toạ độ texture theo phố, cổng vòm, cột đèn, biển hiệu, bảng quảng cáo, nắp rãnh, dây điện |
| `Tools/build_tiles.py` | Gọi `center_gai`. Hình học vẽ (`road_geo`) tách khỏi hình học dùng để hỏi vị trí, nên các ô không chạm phố giữ nguyên từng byte. Thêm bó vỉa quanh mặt phố. Đèn kiểu 1. Dấu #3 ở cao độ 0 |
| `Tools/make_textures.py` | Atlas biển hiệu mới `T_CGSigns_C/E`: biển tên phố, cổng, băng rôn, poster, 32 biển dọc, ô màu. Chạy riêng: `python3 make_textures.py --only cgsigns` |
| `Tools/fetch_scans.py` | Thêm 2 bộ texture quét: `Herring`, `BrickPave` |
| `Tools/check_mesh.py` | Thêm 3 vật liệu vào danh sách hợp lệ |
| `Content/Python/tokyo_import.py` | Thêm 8 texture và 3 vật liệu (`M_TokyoCGBrick`, `M_TokyoCGPaver`, `M_TokyoCGSign`). Shader biển hiệu hiểu 3 chế độ sáng qua UV1.x |
| `Source/TokyoTrip/TokyoCity.cpp` | Cột thứ 5 (tùy chọn) trong mảng điểm là cao độ Z (cm). Đèn kiểu 1 không dựng cột chung, chỉ đặt đèn điểm ở +640 cm. Bỏ cổng hộp thô cũ của dấu #3 |
| `MapData/Tiles/T_01_02.glb`, `T_02_02.glb` | Dựng lại |
| `Content/MapData/shibuya_world.json`, `shibuya_facade.*` | Dựng lại (thay đổi chỉ nằm trong khung Center Gai) |

## 6. Số liệu

| | Trước | Sau |
|---|---|---|
| Tam giác cả bản đồ | 902.477 | 916.727 (+1,6 %) |
| Ô thay đổi | | 2/36 |
| Đèn đường | 1.233 | 1.241 (bỏ 5 đèn chung, thêm 13 cột Center Gai) |
| Cửa trên Center Gai | 26 cửa ở 15 cm | 26 cửa ở 0 cm (đúng mặt phố) |
| Tam giác vật liệu mới | | `CGSign` 8.554, `CGPaver` 228, `CGBrick` 62 |

Đèn điểm vẫn dùng chung bộ 48 đèn của `TokyoCity`, gán cho các đèn gần người chơi nhất. Vì vậy không thêm đèn thường trực nào.

## 7. Ảnh so sánh (trình xem thử three.js, cùng góc máy với ảnh thật)

Lối vào, nhìn từ giao lộ Scramble:

![Lối vào Center Gai: ảnh thật, trước, sau](anh/cg_1_loi_vao.jpg)

Bên trong phố, đoạn đầu:

![Bên trong Center Gai: ảnh thật, trước, sau](anh/cg_2_ben_trong.jpg)

Ban đêm. Ảnh thật ở mục 2, CC BY-SA, nên không chép vào đây:

![Center Gai ban đêm: trước, sau](anh/cg_3_ban_dem.jpg)

**Khớp với ảnh thật:**

- cổng vòm, tay cong và băng rôn;
- biển dọc dày đặc;
- bảng dọc đen trắng cùng biển ngang lớn ở tòa bên trái lối vào;
- ba dải lát với màu và hướng gạch đúng;
- cột đèn ở tiền cảnh bên trái;
- nắp rãnh;
- góc tòa nhà ở cuối tầm nhìn.

**Chưa khớp:** xem mục 9.

## 8. Việc bạn cần làm trong Editor (theo thứ tự)

1. **Sao lưu.** Đóng Editor, chép nguyên thư mục dự án sang chỗ khác. Sau đó mới giải nén gói mới đè lên.
2. **Build C++.** Có sửa `TokyoCity.cpp`.
   1. Mở `TokyoTrip.sln`.
   2. Chọn **Development Editor / Win64**, rồi bấm Build.
   3. Không có class mới, nhưng vẫn nên build khi Editor đang đóng.
   4. Nếu lỗi, gửi tôi nguyên văn dòng lỗi trong Error List.
3. **Nhập lại.** Mở Editor → *Window → Output Log*, ô lệnh ở chế độ **Cmd**, gõ:
   ```
   py tokyo_import.py --reimport
   ```
   Script sẽ:
   - nhập 8 texture mới vào `/Game/Tokyo/Textures/`;
   - tạo `M_TokyoCGBrick`, `M_TokyoCGPaver`, `M_TokyoCGSign` trong `/Game/Tokyo/Materials/`;
   - nhập lại các ô bản đồ, rồi lưu level.
4. **Kiểm tra.**
   - Output Log không báo lỗi biên dịch ở 3 vật liệu mới. Nếu có, dòng lỗi ghi tên vật liệu và dòng HLSL.
   - Bấm Play, rồi đi từ tượng Hachikō qua Scramble về phía tây bắc. Center Gai là phố đi bộ giữa tòa QFRONT
     (tòa kính có màn hình lớn) và tòa đối diện. Cổng vòm ở ngay đầu phố.
   - Dấu #3 nằm sát mặt phố, không lơ lửng. Cổng hộp thô cũ (thanh ngang phát sáng hồng) không còn.
   - Cột cổng và cột đèn chặn người chơi, vì ô bản đồ dùng va chạm *complex as simple*. Biển hiệu trên cao không chặn.
   - Phím **N** sang đêm:
     - bóng cầu, biển tên trên cột, chữ trên tay cổng, LED và băng rôn giữa cổng sáng;
     - đai xanh lá và băng rôn quấn cột không sáng;
     - mặt phố quanh mỗi cột có vũng sáng của đèn điểm.
5. **Chụp cùng góc với ảnh so sánh** (cách đặt camera giống mục 6.7 của `NANG_CAP_DO_HOA_V1.md`, Roll = 0):

   | Góc | Location X, Y, Z (cm) | Pitch | Yaw | FOV ngang |
   |---|---|---|---|---|
   | Lối vào | −1200, −1400, 160 | 11,0 | −134,4 | 63 |
   | Bên trong | −2580, −3270, 160 | 2,7 | −134,4 | 66 |
   | Ban đêm (ảnh 16:9) | −1400, −1700, 160 | 13,2 | −135,2 | 79 |

   Lệnh chụp: `HighResShot 1920x1080`. Ảnh nằm trong `Saved/Screenshots/`.

## 9. Giới hạn, nói thẳng

- **Mặt tiền vẫn là mặt tiền chung** (shader cửa sổ và mô-đun chi tiết), chưa dựng riêng từng tòa như ngoài đời.
  Tầng trệt là cửa cuốn hoặc kính chung, không có hàng hóa trưng bày. Đây là khác biệt lớn nhất còn lại so với ảnh thật.
  *(Đã xử lý tầng trệt ở mục 10. Các tầng trên vẫn là mặt tiền chung.)*
- **Chữ trên biển cố ý không giống ảnh thật**, vì không dùng thương hiệu. Bố cục, kích thước, độ dày đặc và màu nền thì
  theo ảnh.
- **Không có người** (NPC hoãn theo yêu cầu của bạn). Ảnh thật lúc bình thường rất đông.
- Mỗi cột đèn chỉ có **1 đèn điểm**, không phải 5. Năm bóng cầu tự phát sáng qua vật liệu.
- Gần miệng phố có sẵn **bậc 15 cm** giữa quảng trường giao lộ và lối đi bộ. Bậc này có từ trước, không thuộc Center Gai.
- Đoạn phố sau s = 298 m (OSM ghi nhựa đường) và các ngõ ngang vẫn giữ kiểu cũ.
- Trình xem thử three.js:
  - bầu trời xanh làm vùng bóng râm trên mặt lát ngả lạnh hơn ảnh thật;
  - ảnh đêm không có bloom và không có ánh sáng gián tiếp.

  Trong Unreal (Lumen và hậu kỳ của bản V1.0), hai điểm này sẽ khác.

## 10. Phần dựng tiếp: tầng trệt, hạ tầng phố, tương tác, nắng hè

Phần này làm theo yêu cầu đọc từ ảnh `cg_1_loi_vao.jpg`: tầng trệt không còn là tường phẳng, có cột điện và biển báo
như ngoài đời, tòa bên trái thành nhà sách nhiều tầng, cổng vòm có chi tiết cơ khí, chất liệu có bẩn và mòn, ánh nắng
hè buổi trưa, và người chơi đi vào được các cửa hàng.

### 10.0 Nói thẳng trước

**Đã kiểm chứng:**

- `check_mesh.py`: 36 ô, 962.913 tam giác, **KẾT QUẢ: OK**.
- `check_walk.py` (công cụ mới, mục 10.4), dựa trên chính các tam giác va chạm của ô bản đồ:
  - 98/98 cửa hàng trên Center Gai tới được, có chỗ đứng trước cửa và chỗ ra;
  - 18/18 điểm xem thông tin có chỗ đứng;
  - đi thông suốt dọc phố, từ cổng đến cột đèn xa nhất;
  - **KẾT QUẢ: OK**.
- HLSL của 33 vật liệu qua bộ kiểm tra giả lập: 0 lỗi. Đây **không phải** trình biên dịch shader của Unreal.
  Bộ này chỉ bắt lỗi cú pháp, tên biến và kiểu cơ bản.
- So với bản 2719730, chỉ **2 ô** thay đổi: `T_02_02` và `T_03_02`. 34 ô còn lại giống hệt từng byte.
- Ảnh so sánh cùng góc máy với ảnh thật (mục 10.6).

**Chưa kiểm chứng:**

- **C++ chưa được biên dịch** (`TokyoCity.h/.cpp`, `TokyoData.h`, `TokyoDayNight.h/.cpp`). Không có class mới.
- **`tokyo_import.py` chưa chạy trong Editor thật.**
  - Tên 6 thuộc tính hậu kỳ mới (hạt nhiễu, viền màu) trong Python của UE 5.8 chưa đối chiếu được ở đây.
  - Script bỏ qua thuộc tính không có và in cảnh báo, không dừng giữa chừng.
- **Ảnh so sánh là trình xem thử three.js.** Trình này không có Lumen, phản xạ kính thật, hạt nhiễu, DOF hay bóng nắng gắt.
  Ảnh chỉ dùng để xem **bố cục, hình khối, chữ và màu nền**. Phần ánh sáng chỉ đánh giá được trong Unreal.

### 10.1 Yêu cầu và cách làm

| Yêu cầu | Đã làm | Ở đâu |
|---|---|---|
| Tầng trệt không tường phẳng | Mỗi mặt tường nhìn ra phố được chia thành ô cửa hàng rộng 3,2–7 m giữa các trụ ốp. Mỗi ô có tấm chân, kính khung nhôm, cửa kính, hộp cửa cuốn, dải biển phụ, bảng tên và gờ trên. Một số ô có mái bạt, biển vẫy (袖看板), decal dán kính, bảng A, cờ nobori, xe hàng. Tổng cộng 102 ô | `center_gai_shops.py` |
| Chiều sâu nội thất, đèn bên trong | Vật liệu mới `M_TokyoCGShop` vẽ nội thất bằng *interior mapping*: phòng sâu 6 m, vách sau theo loại cửa hàng (16 loại), lớp kệ phía trước, phản xạ kính, cửa cuốn kéo xuống một phần. Đèn trong phòng bật cả ngày lẫn đêm như cửa hàng thật; ban ngày có thêm ánh trời hắt vào | `tokyo_import.py`, atlas `T_CGShop_C/E` |
| Mặt hẹp giữa hai tòa | Không làm cửa hàng nếu phía trước trống dưới 2,5 m. Nếu làm, cửa sẽ quay vào khe khoảng 1,6 m giữa hai tòa và người chơi không tới được | `center_gai.py` (`roomy`) |
| Tòa bên trái là nhà sách nhiều tầng | Biển tên **青葉堂書店** "地下1階〜6階" dưới poster lớn, 4 dải tầng 2F–5F sáng về đêm, danh bạ dọc 6F→B1 ở góc tòa, các ô tầng trệt quanh cổng là hiệu sách. Tên hư cấu | `center_gai_infra.py`, `center_gai_shops.py` |
| Tòa kính bên phải (QFRONT) | **Không đổi hình học.** Shader mặt tiền kính có sẵn từ bản V1.0 đã có khung, rèm, nội thất và phản xạ. Phản xạ thật cần Lumen | |
| Cổng vòm: giữ hình, thêm chi tiết | Đế cột 0,8 m có 8 bu lông và đai ốc, vòng hàn ở 1,95 m và 5,05 m, cửa thăm có 4 vít, hộp đấu dây, ống luồn dây, 3 mối nối mặt bích trên mỗi tay vòm | `center_gai.py` |
| Chữ sắc, không giống font mặc định | Font OFL nhiều kiểu (gothic đậm, minh triều, chữ tròn, chữ UD cho biển báo...), vẽ ở độ phân giải gấp đôi rồi thu nhỏ. Font chỉ dùng để vẽ texture, không nằm trong game và không commit | `fetch_fonts.py`, `cg_shop_art.py` |
| Cột điện | 8 cột bê tông 12 m ở miệng ngõ. Mỗi cột có: xà ngang có giằng, sứ cách điện, giá hạ thế, hộp cáp viễn thông, bậc leo, đèn tay vươn LED, ống bảo vệ sọc vàng đen, biển số cột (渋 宇田川), biển 危険 高電圧, có cột có biển 駐輪禁止. 6 cột có biến áp treo | `center_gai_infra.py` |
| Dây điện võng | 17 nhịp dây giữa các cột (cao thế, hạ thế, viễn thông) và dây xuống tường. Dây vắt ngang phố cao từ 7,6 m trở lên | `center_gai_infra.py` |
| Biển báo, cọc chắn | Biển đường đi bộ (歩行者用道路, 11–翌5) ở cổng, 7 biển cấm xe kèm cọc tiêu (10 cọc), 4 cột chắn ở miệng phố, bảng bản đồ khu phố (渋谷センター街 案内図) có mái và đèn. Kiểu biển chuẩn của Nhật; tên cửa hàng trên bản đồ là hư cấu | `center_gai_infra.py`, `cg_shop_art.py` |
| Chất liệu không phẳng | Bê tông và kim loại có thêm: vệt bẩn chân tường (chỉ trên mặt đứng, theo độ cao), bụi trên mặt hướng lên, độ nhám thay đổi theo nhiễu. Bê tông tối thêm ở chân tường (AO). Kim loại có bụi thì giảm độ kim loại | `tokyo_import.py` |
| Nắng hè buổi trưa | Preset Ngày mặc định 10:30 ngày 19/7 (`DayOfYear` 200, `DayHour` 10,5): mặt trời cao khoảng 68°, bóng ngắn và đậm | `TokyoDayNight.h`, `tokyo_import.py` |
| Hạt nhiễu cảm biến | `DayGrain` 0,1 và `NightGrain` 0,22 đặt vào hậu kỳ của camera người chơi. PPV toàn cảnh: film grain 0,1, viền màu 0,12 | `TokyoDayNight.cpp`, `tokyo_import.py` |
| Cửa hàng vào được | 98 cửa kiểu 1 nằm trong kính, có hộp va chạm ẩn (chỉ kênh Visibility, không chặn người). Nhắc "Vào …", nhấn **E** thì vào phòng nội thất theo loại cửa hàng | `center_gai_shops.py`, `TokyoCity.cpp` |
| Bảng/điểm xem thông tin | 18 điểm: cổng, biển đường đi bộ, bản đồ khu phố, 8 biển số cột, 7 biển cấm xe. Nhắc "Xem: …", nhấn **E** thì mở bảng thông tin tiếng Việt | `center_gai_infra.py`, `TokyoCity.cpp` |
| Va chạm, không kẹt | Mọi vật thể đặt dọc phố được kiểm tra tránh cửa, tường, ô cửa hàng và vật khác. `check_walk.py` kiểm tra lại toàn bộ trên tam giác va chạm thật | `center_gai_infra.py`, `check_walk.py` |

### 10.2 Không đổi ở phần này (nói rõ để khỏi hiểu nhầm)

- **Mặt đường.** Phố chính lát gạch như ngoài đời. Shader nhựa và vạch kẻ của các đường khác đã có vá, nứt, vết bánh xe,
  vết dầu và vạch mòn từ bản V1.0, nên không sửa thêm.
- **Vát cạnh hình học (bevel).** Chưa thêm vào lưới. Cạnh vẫn dựa vào normal map và AO của texture quét.
- **Poster lớn** trên tòa sách giữ nội dung cũ (hư cấu).
- **DOF.** Dùng DOF sẵn có ở chế độ chụp ảnh của nhân vật, không bật DOF thường trực khi chơi.
- **Ban công và lan can các tầng trên** của tòa sách vẫn là mô-đun chi tiết mặt tiền chung.

### 10.3 File đã sửa

| File | Thay đổi |
|---|---|
| `Tools/center_gai_shops.py` (mới) | Ô cửa hàng tầng trệt, đồ bày trước cửa, cửa đi vào được |
| `Tools/cg_shop_art.py` (mới) | Atlas `T_CGShop_C/E` 4096²: nội thất, kệ, cờ, bảng A, decal, biển nhà sách, biển báo, biển số cột, bản đồ khu phố. Mọi nội dung là hư cấu |
| `Tools/center_gai_infra.py` (mới) | Cột điện, dây, biển báo, cọc, cột chắn, bản đồ khu phố, biển nhà sách, điểm xem thông tin |
| `Tools/fetch_fonts.py` (mới) | Tải font OFL từ kho google/fonts vào `Tools/fonts/` (không commit) |
| `Tools/check_walk.py` (mới) | Kiểm tra đi lại trên tam giác va chạm (mục 10.4) |
| `Tools/center_gai.py` | Chi tiết cổng vòm, tòa sách, gọi hai module mới, xuất danh sách điểm thông tin |
| `Tools/build_tiles.py` | Truyền `on_road`/`ground_z` cho module hạ tầng, ghi `"infos"` vào `shibuya_world.json` |
| `Tools/make_textures.py`, `Tools/facade_details.py`, `Tools/check_mesh.py` | Atlas mới, bỏ chi tiết mặt tiền chung ở tầng trệt Center Gai, thêm `CGShop` vào danh sách vật liệu |
| `Content/Python/tokyo_import.py` | Vật liệu `M_TokyoCGShop`, 2 texture mới, phong hóa cho bê tông và kim loại, hạt nhiễu, nắng hè |
| `Source/TokyoTrip/TokyoData.h`, `TokyoCity.h/.cpp` | Cửa kiểu 1 (hộp ẩn trong kính), điểm xem thông tin (`FTokyoInfo`, loại dùng `Look`) |
| `Source/TokyoTrip/TokyoDayNight.h/.cpp` | Mặc định 19/7 lúc 10:30, `DayGrain`/`NightGrain` |
| `MapData/Tiles/T_02_02.glb`, `T_03_02.glb` | Dựng lại |
| `Content/MapData/shibuya_world.json`, `shibuya_facade.*` | Dựng lại |

### 10.4 Công cụ kiểm tra đi lại `check_walk.py`

```
cd Tools
python check_walk.py            # in kết quả, mã thoát 1 nếu có lỗi
python check_walk.py --png      # thêm ảnh bản đồ vùng đi được
```

Cách làm:

1. Đọc mọi ô `.glb` chạm vùng Center Gai.
2. Bỏ các vật liệu mặt đất (đường, vỉa hè, gạch lát, nắp cống...).
3. Cắt các tam giác còn lại vào dải thân người (cao 0,45–1,85 m), rồi vẽ lên lưới 10 cm.
4. Nới vùng cấm thêm 0,34 m, bằng bán kính capsule nhân vật.
5. Loang từ dấu #3 ở cổng ra khắp vùng đi được.

Từ vùng loang đó, công cụ kiểm tra:

- mỗi cửa kiểu 1 có chỗ đứng (0,6 m) và chỗ ra (1,5 m) trước cửa;
- mỗi điểm thông tin có chỗ đứng;
- cột đèn xa nhất của phố tới được.

Chạy mất khoảng 2 giây.

Giới hạn: bậc cao dưới 45 cm (MaxStepHeight) được coi là đi được nhờ dải cắt bắt đầu ở 0,45 m. Công cụ không mô phỏng
nhảy hay dốc.

### 10.5 Số liệu

| | Bản 2719730 | Bây giờ |
|---|---|---|
| Tam giác cả bản đồ | 916.727 | 962.913 (+5,0 %) |
| Ô thay đổi | | 2/36 |
| Ô cửa hàng / cửa vào được trên Center Gai | 0 / 0 | 102 / 98 |
| Cột điện / biến áp / nhịp dây | 0 | 8 / 6 / 17 |
| Biển báo / cọc tiêu / cột chắn / bản đồ khu phố | 0 | 8 / 10 / 4 / 1 |
| Điểm xem thông tin | 0 | 18 |
| Tam giác vật liệu `CGShop` / `CGSign` | 0 / 8.554 | 6.100 / 8.504 |

### 10.6 Ảnh so sánh (trình xem thử three.js, cùng góc máy với ảnh thật)

Trái: ảnh thật CC0 (giống mục 7). Giữa: bản 2719730. Phải: bản mới.

Lối vào, nhìn từ giao lộ Scramble:

![Lối vào Center Gai: ảnh thật, bản 2719730, bản mới](anh/cg_4_loi_vao_v2.jpg)

Bên trong phố, đoạn đầu:

![Bên trong Center Gai: ảnh thật, bản 2719730, bản mới](anh/cg_5_ben_trong_v2.jpg)

**Gần ảnh thật hơn trước:**

- tầng trệt là dãy cửa hàng kính có nội thất, bảng tên, mái bạt, bảng A và cờ;
- tòa bên trái có biển nhà sách và dải tầng;
- có cột điện, biến áp và dây võng ở các ngõ;
- có biển báo và cột chắn ở miệng phố.

**Vẫn khác ảnh thật:**

- không có người;
- ánh sáng của trình xem thử phẳng hơn Unreal;
- chữ và tên cửa hàng cố ý khác (không dùng thương hiệu).

### 10.7 Việc bạn cần làm trong Editor

1. **Sao lưu** như mục 8.1.
2. **Build C++** như mục 8.2. Lần này có sửa `TokyoData.h`, `TokyoCity.h/.cpp` và `TokyoDayNight.h/.cpp`.
   Nếu lỗi, gửi tôi nguyên văn dòng lỗi trong Error List.
3. **Nhập lại.** Trong Output Log (chế độ **Cmd**), gõ:
   ```
   py tokyo_import.py --reimport
   ```
   - Script nhập `T_CGShop_C`, `T_CGShop_E` và tạo `M_TokyoCGShop`.
   - Script dựng lại `M_TokyoConcrete` và `M_TokyoMetal` (thêm phong hóa).
   - Xem Output Log có dòng cảnh báo bắt đầu bằng tên thuộc tính hậu kỳ không (ví dụ `film_grain_intensity_shadows`).
     Nếu có, thuộc tính đó không tồn tại trong bản UE của bạn và đã bị bỏ qua. Gửi tôi dòng đó.
4. **Kiểm tra trong game.**
   - Đứng ở miệng phố, ban ngày: bóng ngắn và đậm, mặt kính các cửa hàng thấy phòng bên trong.
   - Đến gần một cửa hàng kính: dòng nhắc "Vào …" hiện ra. Nhấn **E** để vào. Khi ra, nhân vật đứng ngay trước cửa.
   - Nhìn vào biển số trên cột điện, biển cấm xe, bản đồ khu phố, chân cột cổng: dòng nhắc "Xem: …" hiện ra.
     Nhấn **E** để mở bảng thông tin.
   - Đi dọc phố, đi vòng quanh cột cổng, cột điện, cột chắn và cọc tiêu: không bị kẹt.
   - Phím **N** sang đêm: dải tầng nhà sách và nội thất cửa hàng sáng, hạt nhiễu rõ hơn ban ngày.
   - Chọn actor `TokyoDayNight` trong Outliner: `Day Of Year` = 200, `Day Hour` = 10,5, `Day Grain` = 0,1.
5. **Chụp cùng góc** theo bảng ở mục 8.5, rồi gửi tôi để so với ảnh thật.

### 10.8 Giới hạn, nói thẳng

- Các tầng trên vẫn là mặt tiền chung. Tòa sách chỉ khác ở biển, dải tầng và danh bạ.
- Nội thất cửa hàng là ảnh vẽ trên vật liệu kính (*interior mapping*), không phải phòng 3D.
  Khi nhấn **E**, người chơi vào phòng nội thất chung của trò chơi theo loại cửa hàng.
- Chưa có vát cạnh hình học.
- Hạt nhiễu và viền màu dùng hậu kỳ có sẵn của Unreal, không mô phỏng một cảm biến cụ thể.
- Không có người (NPC hoãn theo yêu cầu của bạn).
