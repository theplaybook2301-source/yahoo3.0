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
