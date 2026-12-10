# Thành phố lung linh: mô hình bo tròn, tán cây tròn, pha màu, vật liệu như ngoài đời

Tài liệu này nối tiếp [`NANG_CAP_DO_HOA_V1.md`](NANG_CAP_DO_HOA_V1.md) và [`CENTER_GAI.md`](CENTER_GAI.md).
Yêu cầu của giai đoạn này:

- thành phố đẹp hơn, màu pha trộn chứ không đơn sắc;
- hình khối tròn và cong thay cho khối hộp; tán cây và cột đèn không còn trông như game cũ;
- vật liệu như ngoài đời, không phẳng; biển hiệu và tờ giấy dán tường có chất giấy, chất bạt và có chuyển động.

Nguyên tắc: **chỉ thêm, không xóa.** Các khối cũ (hộp, trụ, cầu) vẫn được tạo như trước. Khi có mô hình mới, chúng
chỉ bị ẩn hình. Va chạm, bấm E (vào cửa, mua nước, gửi thư, đóng dấu) và vị trí đèn vẫn dùng đúng các khối cũ. Thiếu file
mô hình mới thì game tự quay về khối cũ.

## 0. Nói thẳng trước: phần nào đã kiểm chứng, phần nào chưa

| Hạng mục | Trạng thái |
|---|---|
| Script sinh dữ liệu (`make_city_props.py`, `make_posters.py`, `make_props.py`, `build_tiles.py`) | **Đã chạy thật.** Ra 12 mô hình đồ vật mới, 3 cây mới, atlas áp phích, 905 vị trí áp phích |
| Kiểm tra glTF chính thức (gltf-validator của Khronos) | **Đã chạy:** 17/17 file trong `MapData/Props` 0 lỗi, 0 cảnh báo. 36 ô bản đồ: `KET QUA: OK` (962.913 tam giác, không đổi) |
| Kiểm tra đi lại (`check_walk.py`) | **Đã chạy:** 98/98 cửa hàng Center Gai tới được, 18/18 điểm xem thông tin, phố thông suốt |
| Hướng mặt tam giác | **Đã kiểm bằng script:** 100% tam giác của mọi đồ vật cùng chiều với pháp tuyến; đã bỏ tam giác suy biến ở đỉnh mặt tròn xoay |
| HLSL của vật liệu trong `tokyo_import.py` | **Đã kiểm bằng bộ giả lập** (giả lập API `unreal`, biên dịch thử HLSL): 36 vật liệu, 0 lỗi. **Chưa qua trình biên dịch vật liệu của Unreal** |
| C++ (`TokyoCity.h/.cpp`) | **Chưa biên dịch bằng Unreal.** Phiên này không có Unreal và không vào được máy của bạn. Các hàm mới đã được tách ra và biên dịch thử bằng clang và gcc (`-Wall -Wextra -Wshadow`) với chữ ký API UE 5.x giả lập: 0 lỗi, 0 cảnh báo. Bạn vẫn phải build (file cập nhật tự build) |
| Ảnh trước/sau | **Ảnh từ trình xem thử three.js**, dựng trên đúng các file `.glb` và dữ liệu mà Unreal đọc. **Không phải ảnh chụp từ Unreal:** ánh sáng, Lumen, vật liệu chỉ là bản mô phỏng gần đúng. Gió (áp phích, rèm vải, lá) và chỉnh màu hậu kỳ **không có** trong trình xem, chỉ có trong Unreal |
| FPS | **Chưa đo.** Mục 5 chỉ là số đếm tam giác và instance |

## 1. Đã làm gì

### 1.1. Đồ vật phố bo tròn (thay khối hộp)

Tất cả sinh bằng code trong `Tools/make_city_props.py`. Kỹ thuật:

- mặt tròn xoay (lathe), ống uốn theo đường cong có nắp tròn (sweep), hộp bo góc có pháp tuyến chính xác;
- xà cong kiểu *sori* cho cổng torii;
- tượng tạc mượt bằng trường khoảng cách (SDF) và surface nets;
- AO nướng sẵn vào UV1.x; UV1.y trộn hai màu (Color → Color2) theo chiều cao, để không đơn sắc.

| Mô hình | Tam giác | Thay cho | Điểm chính |
|---|---|---|---|
| `City_Lamp` | 2.580 | trụ + 2 hộp | chân đế, thân thon, tay vươn cong kiểu cổ thiên nga, chóa đèn giọt nước phát sáng mặt dưới |
| `City_Vending` | 10.362 | 3 hộp | thân bo góc, ô kính sáng có 3 hàng × 7 chai nhiều màu, nút, khay lấy; 4 màu thân |
| `City_PostBox` | 1.392 | trụ + 2 hộp | thân trụ đỉnh vòm, khe thư cong, bảng giờ lấy thư |
| `City_Lantern` | 1.656 | khối cầu | đèn lồng chōchin có gân, nắp và đáy đen |
| `City_Torii` | 5.396 | trụ + 3 hộp | cột tròn, xà kasagi cong vểnh hai đầu, xà nuki, đế đen |
| `City_Door` | 4.880 | 4 hộp | cửa kính hai cánh, khung nhôm, tay đẩy mạ crôm |
| `City_Sign` | 1.736 | hộp | hộp đèn biển hiệu bo góc, viền tối, mặt hai tông màu |
| `City_StampStand` | 4.884 | 4 khối | bàn gỗ, trụ, bảng sáng, con dấu có tay cầm |
| `City_Hachiko` | 27.184 | 10 khối | tượng chó ngồi cách điệu bằng đồng (gỉ xanh trong khe), bệ đá. Không sao chép tác phẩm thật |
| `City_Moyai` | 38.712 | 6 hộp | tượng đầu đá cách điệu, bệ |
| `City_Poster` | 260 | (mới) | tờ áp phích 0,45 × 0,90 m, mép dưới bung keo, 2 miếng băng dính chéo ở góc trên |
| `City_Noren` | 568 | (mới) | rèm vải noren 3 tấm treo trên thanh tre, móc đen |

### 1.2. Tán cây tròn, dày, mềm (`Tools/make_props.py`)

- Vẫn 3 loài (keyaki, ginkgo, phong), giữ tên file và tên slot.
- Đầu cành được gom thành 8–11 **khối tán hình elip** bằng k-means có định hạt giống.
- Lá nhỏ (0,6–0,72 m) phủ dày trên vỏ các khối tán; lá nằm sâu trong khối khác thì bỏ để mesh nhẹ.
- **Pháp tuyến lá** lấy theo trường tròn của hợp các khối tán. Nhờ vậy tán cây có bóng tròn, mềm như cây thật, không lộ
  từng tấm lá phẳng.
- **UV2 = AO trong tán**: lá ngoài sáng, ruột tán và mặt dưới tối; cành nằm trong tán cũng tối hơn. UV2.y = 1 đánh dấu
  "có dữ liệu", nên mesh cũ không có UV2 vẫn hiển thị như cũ.
- Vật liệu lá `M_TokyoLeaves` thêm **pha màu theo chùm** (vàng chanh ↔ xanh rêu, theo UV1.y). Lá ngoài nắng ấm và sáng,
  ruột tán xanh lam đậm; độ trong mờ (SSS) giảm vào trong. Mùa thu đổi màu vẫn giữ nguyên.

| Cây | Trước (tam giác) | Sau (tam giác) |
|---|---|---|
| Keyaki | 6.512 | 11.308 |
| Ginkgo | 3.040 | 7.628 |
| Phong | 3.688 | 7.898 |

### 1.3. Pha màu cho thành phố

- **Mặt tiền** (`M_TokyoFacade`):
  - Mỗi tòa thêm một màu nhấn từ bảng 8 màu hài hòa: gạch nung, kem ấm, xanh xám lá, xanh bụi, hồng đất, vàng mù tạt,
    tím khói, ngà. Màu nhấn trộn vào màu gốc (nhà ở 50–85%, văn phòng 18–38%) và giữ gần độ sáng cũ.
  - **Dải chân đế** ở tầng trệt dùng màu bổ trợ tối hơn (60% số tòa).
  - **Gờ sàn / lan can ban công** sáng màu bê tông ở từng tầng (nhà ở, một phần văn phòng).
  - Bảng màu gốc, cửa sổ, kính và bụi bẩn giữ nguyên.
- **Đồ vật:** mỗi vật liệu có hai màu (Color → Color2) theo chiều cao; biển hiệu mới lấy màu thứ hai lệch sắc độ 18°.
- **Hậu kỳ** (`setup_post`): bão hòa +8%, tương phản +4%. Vùng sáng hơi ấm, vùng tối hơi lạnh (tách tông rất nhẹ, không
  kiểu phim xanh-cam). `ATokyoDayNight` không đụng vào các mục này.

### 1.4. Vật liệu như ngoài đời, giấy và vải có chuyển động

Vật liệu mới `M_TokyoProp` dùng chung cho đồ vật. Tham số `Kind` chọn bề mặt:

| Kind | Bề mặt | Chi tiết bằng shader |
|---|---|---|
| 0 | sơn | mặt sơn hơi gợn (vỏ cam), vết xước lộ kim loại, vệt nước chảy dọc mặt đứng |
| 1 | nhựa | vân hạt mịn, độ bóng đổi nhẹ, khe góc nhám hơn |
| 2 | kim loại | xước chải theo một hướng |
| 3 | gỗ | vân và thớ gỗ (pháp tuyến + màu đậm nhạt) |
| 4 | đá | hạt đá lốm đốm, rỗ, loang màu |
| 5 | đồng | gỉ xanh đọng trong khe (theo AO) và mặt trên; chỗ hay sờ bóng sáng |
| 6 | tấm tán sáng | mặt đèn phát sáng, sáng hơn về đêm |
| 7 | giấy / bạt | sợi giấy |

Mọi Kind đều có ướt khi mưa (`Wetness`), bụi theo hướng lên và AO nướng sẵn.

- **Áp phích giấy** (`M_TokyoPoster`, hai mặt, masked):
  - 8 mẫu tự vẽ trong `T_Posters_C` (lễ hội mùa hè, live, triển lãm, sale, thông báo, du lịch, kịch, chợ đồ cũ), font
    OFL, không thương hiệu thật.
  - Màu phai nắng, sợi giấy, nếp gấp, vết bẩn, mép rách, góc rách.
  - **Gió:** mép dưới bay phần phật theo tham số `Wind` của MPC (WPO dọc pháp tuyến, giới hạn −4…15 cm). Mép dán băng
    dính đứng yên.
  - Ô mẫu lấy từ `PerInstanceCustomData[0]` do C++ đặt theo dữ liệu, thiếu thì chọn ngẫu nhiên.
  - 905 tờ dán cạnh cửa các cửa hàng, quán, ga (`build_tiles.py`, tỉ lệ theo loại chỗ). Có kiểm tra để giấy nằm phẳng
    trên tường thật, không lơ lửng ở góc nhà.
- **Rèm noren** (`M_TokyoCloth`, Two Sided Foliage):
  - Vải canvas dệt (pháp tuyến sợi), 5 màu nhuộm (chàm, đỏ gạch, trắng ngà, nâu, đen), hoa văn tròn và viền, không có chữ.
  - Ánh sáng xuyên qua vải.
  - **Gió:** đung đưa theo `Wind`, mép dưới lắc nhiều nhất.
  - Quán nhậu luôn có rèm; quán ăn có rèm theo `NorenRestaurantChance` (0,45). Tổng 469 rèm.
- **Biển hiệu cũ** (`M_TokyoSign`, `M_TokyoCGSign`, chỉ thêm):
  - Mặt hộp đèn sáng hơi không đều như có đèn LED phía sau.
  - Băng rôn và biển sơn không phát sáng (chế độ −2) thành **vải canvas**: sợi dệt khi nhìn gần, nhám, bạc màu nhẹ.
  - Màu chữ và độ sáng gốc giữ nguyên.

## 2. Từng file đã sửa / thêm

| File | Sửa gì |
|---|---|
| `Tools/make_city_props.py` (**mới**) | sinh 12 mô hình `MapData/Props/City_*.glb` (khoảng 2–3 giây) |
| `Tools/make_posters.py` (**mới**) | vẽ atlas `MapData/Textures/T_Posters_C.png` (1024², 4 × 2 ô) |
| `Tools/make_props.py` | cây: khối tán, lá dày, pháp tuyến tròn, UV2 AO; `write_glb` ghi thêm TEXCOORD_2 khi mesh có (tùy chọn, các file khác không đổi) |
| `Tools/build_tiles.py` | thêm khóa `"posters"` và `stats.posters` vào `shibuya_world.json`. Ô bản đồ không đổi |
| `Content/MapData/shibuya_world.json` | sinh lại: chỉ thêm `posters` (đã so sánh JSON: các khóa khác giữ nguyên) |
| `Content/Python/tokyo_import.py` | thêm `M_TokyoProp`, `M_TokyoPoster`, `M_TokyoCloth`; nhập 12 mô hình mới (`import_city_props`, thiếu file chỉ cảnh báo); gán mesh/vật liệu cho actor `TokyoCity`; lá/vỏ cây đọc UV2; mặt tiền pha màu; biển hiệu có bề mặt; chỉnh màu hậu kỳ |
| `Source/TokyoTrip/TokyoCity.h/.cpp` | thuộc tính mới (mục 3.3); `PropPaint`, `MakeVisual`, `PropXf`, `HideOld`, `BuildPosters`, `BuildNoren`; các hàm dựng cũ thêm phần mô hình bo tròn ở cuối |
| `MapData/Props/Tree_*.glb` | cây mới |
| `MapData/Props/City_*.glb`, `MapData/Textures/T_Posters_C.png` (**mới**) | dữ liệu mới |

## 3. Việc bạn cần làm

### 3.1. Cập nhật (như mọi lần)

1. Đóng Unreal Editor.
2. Bấm shortcut **"TokyoTrip - Cap nhat va choi"** trên Desktop.
3. File cập nhật tự tải bản mới, **build C++** (vì `TokyoCity` thay đổi), rồi **nhập lại dữ liệu** (vì `MapData` và
   `Content/Python` thay đổi). Lần này phải biên dịch 3 vật liệu mới và nhập lại 3 cây cùng 12 mô hình, nên lâu hơn bình
   thường một chút. Chờ tới dòng *"Da nhap xong"*.

Nếu build C++ báo lỗi: chụp các dòng có chữ `error` gửi cho Claude. Phần C++ chưa qua trình biên dịch của Unreal (mục 0).

### 3.2. Kiểm tra nhanh trong game

| Chỗ xem | Cần thấy |
|---|---|
| Đèn đường | cột thon, tay cong, chóa giọt nước; ban đêm đèn điểm vẫn sáng ở đầu cột |
| Máy bán nước | ô kính có chai nhiều màu; bấm E vẫn mua được |
| Cửa hàng | cửa kính hai cánh; bấm E vẫn vào được |
| Quán nhậu | đèn lồng có gân, rèm noren đung đưa khi có gió |
| Tường cạnh cửa | áp phích giấy, mép dưới bay nhẹ khi có gió |
| Cây | tán tròn dày; lá ngoài sáng, ruột tán tối |
| Tòa nhà | màu đa dạng hơn, có dải chân đế và gờ sàn sáng |

Ghi chú về gió và va chạm:

- Gió mạnh hơn khi trời mưa; có thể chỉnh tham số `Wind` của MPC.
- Mô hình mới **không có va chạm**. Bạn vẫn va vào khối cũ đã ẩn, nên chỗ đứng và đi lại giống hệt trước.

### 3.3. Chỉnh hoặc tắt (actor `TokyoCity` trong level, nhóm **Tokyo|Round Props**)

| Thuộc tính | Mặc định | Ý nghĩa |
|---|---|---|
| `bUseRoundProps` | bật | tắt = quay lại toàn bộ khối cũ (không cần nhập lại) |
| `PropMaterial` | `M_TokyoProp` | thiếu thì đồ vật dùng `M_TokyoPaint` như cũ |
| `LampMesh` … `NorenMesh` | `City_*` | xóa một ô = đồ vật đó dùng lại khối cũ |
| `PropCullDistance` | 220 m | xa hơn thì ẩn đồ vật |
| `DetailCullDistance` | 70 m | xa hơn thì ẩn áp phích và rèm |
| `NorenRestaurantChance` | 0,45 | tỉ lệ quán ăn có rèm |
| `MeshYaw`, `MeshMirrorY`, `MeshScale` | do script đặt | giống `TokyoStreetDressing`; không cần đụng |

Chỉnh màu hậu kỳ nằm ở PostProcessVolume:

- Color Grading → Global → Saturation / Contrast;
- Highlights → Gain;
- Shadows → Gain.

## 4. Ảnh trước/sau (trình xem three.js, cùng camera)

Vật liệu trong trình xem chỉ gần đúng (mục 0). Trong Unreal có Lumen, ướt mưa, gió và chỉnh màu hậu kỳ.

**Cây nhìn từ trên cao, nắng sau lưng:** tán thành khối tròn dày, pha vàng chanh ở ngoài và xanh đậm bên trong.

![cây trên cao](anh/lung_linh_1_cay_tren_cao.jpg)

**Dưới tán cây:** tán dày hơn hẳn, bóng mềm.

![dưới tán](anh/lung_linh_2_cay_duoi_tan.jpg)

**Cửa quán nhậu:**

- đèn lồng có gân thay khối cầu đỏ;
- cửa kính hai cánh thay hộp đen;
- rèm noren có hoa văn tròn;
- hộp đèn biển hiệu hai tông màu;
- tòa bên cạnh có dải chân đế và gờ sàn.

![quán nhậu](anh/lung_linh_3_cua_quan_nhau.jpg)

**Áp phích giấy cạnh cửa:** băng dính chéo ở góc, mép dưới bung keo, chữ đọc đúng chiều.

![áp phích](anh/lung_linh_4_ap_phich_giay.jpg)

**Máy bán nước và cửa hàng:** chai nhiều màu, khay lấy, cửa kính (ảnh chụp trước khi đổi cây).

![máy bán nước](anh/lung_linh_5_may_ban_nuoc.jpg)

**Màu tòa nhà nhìn từ trên cao:** gạch nung, tím khói, xanh bụi, kem, thay cho một dải xám nâu.

![màu tòa nhà](anh/lung_linh_6_mau_toa_nha.jpg)

**Điểm đóng dấu:** bàn gỗ có con dấu, bảng sáng bo góc, cột đèn mới ở xa.

![đóng dấu](anh/lung_linh_7_pho_dong_dau.jpg)

## 5. Số liệu

| | Số lượng | Tam giác mỗi cái |
|---|---|---|
| Đèn đường | 1.228 | 2.580 |
| Máy bán nước | 201 | 10.362 |
| Hòm thư | 35 | 1.392 |
| Cửa có cửa kính mới | 1.939 | 4.880 |
| Rèm noren | 469 | 568 |
| Áp phích | 905 | 260 |
| Cây | 1.175 | 7.628–11.308 |
| Bàn đóng dấu | 6 | 4.884 |

Đồ vật dùng Nanite; lá cây là Nanite masked như trước. Áp phích và rèm ẩn sau 70 m, đồ vật khác sau 220 m.
Số tam giác tăng nhiều nhất ở cây (gần gấp đôi) và máy bán nước.

Nếu thiếu FPS:

- giảm `PropCullDistance` / `DetailCullDistance`;
- hoặc tắt `bUseRoundProps`;
- hoặc hạ mức chất lượng bằng phím G.

## 6. Giới hạn, nói thẳng

- C++ và vật liệu **chưa được Unreal biên dịch** trong phiên này. Nếu một vật liệu báo lỗi, đồ vật vẫn hiện nhưng màu
  xám phẳng. Gửi Output Log cho Claude để sửa.
- Mesh cây dùng TEXCOORD_2 giống các ô bản đồ hiện tại (mặt tiền đã dùng UV2 từ trước). Nếu bản Unreal của bạn không
  nhập kênh này, cây vẫn hiện đúng như bản cũ, chỉ mất AO trong tán.
- Chưa có NPC (theo yêu cầu).
- Ảnh trong tài liệu không phải ảnh Unreal.
