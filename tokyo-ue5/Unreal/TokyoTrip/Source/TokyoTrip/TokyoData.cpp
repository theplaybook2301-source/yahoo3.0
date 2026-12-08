#include "TokyoData.h"
#include <initializer_list>

namespace
{
	constexpr uint32 M(int32 Menu) { return 1u << Menu; }
}

const TArray<FTokyoItem>& TokyoData::Items()
{
	static TArray<FTokyoItem> List;
	if (List.Num() > 0)
	{
		return List;
	}

	auto Add = [](const TCHAR* Id, const TCHAR* Name, int32 Price, uint32 Menus, bool bEatHere,
		const TCHAR* OnBuy, const TCHAR* OnUse, const TCHAR* Text, bool bConsumable = true)
	{
		FTokyoItem I;
		I.Id = FName(Id);
		I.Name = Name;
		I.Price = Price;
		I.Menus = Menus;
		I.bEatHere = bEatHere;
		I.bConsumable = bConsumable;
		I.JournalOnBuy = OnBuy ? FName(OnBuy) : NAME_None;
		I.JournalOnUse = OnUse ? FName(OnUse) : NAME_None;
		I.UseText = Text;
		List.Add(I);
	};

	using namespace TokyoMenu;

	// Konbini: do an cho vao tui
	Add(TEXT("onigiri_sake"), TEXT("Cơm nắm cá hồi"), 160, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Kéo theo số 1-2-3 trên vỏ, rong biển vẫn giòn rụm. Ngon!"));
	Add(TEXT("onigiri_tuna"), TEXT("Cơm nắm cá ngừ mayo"), 150, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Món cơm nắm bán chạy nhất Nhật Bản, béo và mặn mòi."));
	Add(TEXT("tamago_sando"), TEXT("Sandwich trứng"), 280, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Bánh mềm như bông, nhân trứng béo ngậy."));
	Add(TEXT("karaage_kun"), TEXT("Gà rán karaage (hộp nhỏ)"), 240, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Nóng hổi từ tủ kính cạnh quầy thu ngân."));
	Add(TEXT("bento"), TEXT("Cơm hộp bento"), 580, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Nhân viên hỏi \"Hâm nóng nhé?\" và bạn gật đầu. Cơm ấm, đủ món."));
	Add(TEXT("melonpan"), TEXT("Bánh mì dưa lưới"), 150, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Vỏ giòn ngọt như bánh quy. Thật ra bánh không có vị dưa!"));
	Add(TEXT("pudding"), TEXT("Bánh pudding caramel"), 200, M(KonbiniFood), false, TEXT("konbini"), nullptr,
		TEXT("Mịn, mát, vị caramel đắng nhẹ."));

	// Do uong: konbini va may ban hang tu dong
	Add(TEXT("ocha"), TEXT("Trà xanh chai"), 150, M(KonbiniDrink) | M(Vending), false, TEXT("vending"), nullptr,
		TEXT("Trà xanh không đường, mát lạnh."));
	Add(TEXT("coffee_can"), TEXT("Cà phê lon nóng"), 130, M(KonbiniDrink) | M(Vending), false, TEXT("vending"), nullptr,
		TEXT("Lon nóng hổi, cầm ấm cả tay."));
	Add(TEXT("water"), TEXT("Nước suối"), 110, M(KonbiniDrink) | M(Vending), false, TEXT("vending"), nullptr,
		TEXT("Nước mát lạnh sau một chặng đi bộ."));
	Add(TEXT("sports_drink"), TEXT("Nước điện giải"), 160, M(KonbiniDrink) | M(Vending), false, TEXT("vending"), nullptr,
		TEXT("Hợp khi đi bộ cả ngày dưới nắng."));
	Add(TEXT("milk_tea"), TEXT("Trà sữa đóng chai"), 160, M(KonbiniDrink) | M(Vending), false, TEXT("vending"), nullptr,
		TEXT("Ngọt dịu, thơm mùi trà đen."));
	Add(TEXT("ramune"), TEXT("Soda bi"), 180, M(KonbiniDrink) | M(Vending), false, TEXT("vending"), nullptr,
		TEXT("Ấn viên bi xuống... pốc! Bọt sủi tràn lên tay."));

	// Konbini: do dung
	Add(TEXT("postcard"), TEXT("Bưu thiếp Shibuya (kèm tem)"), 250, M(KonbiniGoods) | M(Souvenir), false, nullptr, nullptr,
		TEXT("Viết vài dòng rồi bỏ vào hòm thư màu đỏ để gửi đi."), false);
	Add(TEXT("umbrella"), TEXT("Ô nhựa trong suốt"), 600, M(KonbiniGoods), false, nullptr, nullptr,
		TEXT("Chiếc ô \"quốc dân\" của Tokyo. Trời mưa là ai cũng có một chiếc."), false);
	Add(TEXT("onsen_towel"), TEXT("Khăn mặt nhỏ"), 300, M(KonbiniGoods), false, nullptr, nullptr,
		TEXT("Khăn nhỏ để lau tay, vì nhà vệ sinh công cộng ít khi có giấy lau tay."), false);

	// Quan ramen
	Add(TEXT("ramen_shoyu"), TEXT("Ramen xì dầu"), 950, M(Ramen), true, TEXT("ramen"), nullptr,
		TEXT("Nước dùng trong, thơm xì dầu. Bạn húp mì thành tiếng, ở đây là bình thường!"));
	Add(TEXT("ramen_tonkotsu"), TEXT("Ramen xương heo tonkotsu"), 1050, M(Ramen), true, TEXT("ramen"), nullptr,
		TEXT("Nước dùng trắng đục, béo ngậy, sợi mì mảnh. Ngon tới giọt cuối."));
	Add(TEXT("gyoza"), TEXT("Há cảo gyoza (6 cái)"), 400, M(Ramen) | M(Izakaya), true, nullptr, nullptr,
		TEXT("Đáy giòn, nhân mọng nước. Chấm giấm, xì dầu và chút dầu ớt."));
	Add(TEXT("ajitama"), TEXT("Thêm trứng lòng đào"), 150, M(Ramen), true, nullptr, nullptr,
		TEXT("Lòng đỏ sánh như mật, ngấm vị xì dầu."));

	// Quan com teishoku
	Add(TEXT("gyudon"), TEXT("Cơm bò gyudon"), 550, M(Teishoku), true, TEXT("ramen"), nullptr,
		TEXT("Nhanh, rẻ, no. Món quen của dân văn phòng Tokyo."));
	Add(TEXT("katsu_curry"), TEXT("Cơm cà ri katsu"), 900, M(Teishoku), true, TEXT("ramen"), nullptr,
		TEXT("Cà ri Nhật ngọt dịu, miếng thịt chiên giòn rụm."));
	Add(TEXT("tempura_soba"), TEXT("Mì soba tempura"), 1100, M(Teishoku), true, TEXT("ramen"), nullptr,
		TEXT("Mì kiều mạch thanh, tôm tempura giòn."));
	Add(TEXT("tonkatsu"), TEXT("Cơm thịt heo chiên tonkatsu"), 1200, M(Teishoku), true, TEXT("ramen"), nullptr,
		TEXT("Kèm bắp cải thái chỉ và súp miso, ăn thêm cơm miễn phí."));

	// Quan sushi
	Add(TEXT("sushi_set"), TEXT("Sushi tổng hợp 10 miếng"), 1800, M(Sushi), true, TEXT("ramen"), nullptr,
		TEXT("Cá tươi rói. Chấm xì dầu phía cá, đừng nhúng cả miếng cơm."));
	Add(TEXT("salmon_nigiri"), TEXT("Nigiri cá hồi (2 miếng)"), 320, M(Sushi), true, nullptr, nullptr,
		TEXT("Cá hồi béo, tan trong miệng."));
	Add(TEXT("tamago_nigiri"), TEXT("Nigiri trứng ngọt"), 160, M(Sushi), true, nullptr, nullptr,
		TEXT("Trứng cuộn ngọt nhẹ, món người ta nói để thử tay nghề đầu bếp."));
	Add(TEXT("miso"), TEXT("Súp miso"), 200, M(Sushi) | M(Teishoku), true, nullptr, nullptr,
		TEXT("Uống trực tiếp từ bát, không cần thìa."));

	// Quan ca phe
	Add(TEXT("matcha_latte"), TEXT("Matcha latte"), 580, M(Cafe), true, TEXT("cafe"), nullptr,
		TEXT("Trà xanh đánh bọt với sữa, đắng nhẹ rồi ngọt hậu."));
	Add(TEXT("drip_coffee"), TEXT("Cà phê pha tay"), 480, M(Cafe), true, nullptr, nullptr,
		TEXT("Pha chậm từng giọt, quán kissaten kiểu cũ rất chuộng."));
	Add(TEXT("cheesecake"), TEXT("Bánh phô mai Nhật"), 520, M(Cafe), true, nullptr, nullptr,
		TEXT("Mềm xốp, rung rinh như bông."));
	Add(TEXT("pancake"), TEXT("Bánh pancake dày"), 1100, M(Cafe), true, nullptr, nullptr,
		TEXT("Ba tầng bánh cao, bơ và mật ong chảy xuống."));

	// Izakaya
	Add(TEXT("yakitori"), TEXT("Xiên gà yakitori (3 xiên)"), 600, M(Izakaya), true, TEXT("izakaya"), nullptr,
		TEXT("Nướng than hoa, sốt tare ngọt mặn."));
	Add(TEXT("edamame"), TEXT("Đậu nành luộc edamame"), 380, M(Izakaya), true, TEXT("izakaya"), nullptr,
		TEXT("Món nhắm đầu tiên ai cũng gọi."));
	Add(TEXT("izakaya_karaage"), TEXT("Gà rán karaage"), 580, M(Izakaya), true, TEXT("izakaya"), nullptr,
		TEXT("Vắt chanh lên trước khi ăn... hỏi bạn bàn trước đã nhé!"));
	Add(TEXT("oolong"), TEXT("Trà ô long"), 380, M(Izakaya), true, TEXT("izakaya"), nullptr,
		TEXT("Cả bàn nâng ly: Kanpai!"));
	Add(TEXT("draft_beer"), TEXT("Bia tươi"), 600, M(Izakaya), true, TEXT("izakaya"), nullptr,
		TEXT("Cả bàn nâng ly: Kanpai!"));

	// Qua luu niem
	Add(TEXT("chopsticks"), TEXT("Đũa sơn mài"), 1200, M(Souvenir), false, TEXT("souvenir"), nullptr,
		TEXT("Đôi đũa sơn bóng, món quà nhỏ mà ý nghĩa."), false);
	Add(TEXT("furoshiki"), TEXT("Khăn gói furoshiki"), 1800, M(Souvenir), false, TEXT("souvenir"), nullptr,
		TEXT("Tấm vải vuông gói được mọi thứ, từ hộp cơm đến chai rượu."), false);
	Add(TEXT("daruma"), TEXT("Búp bê Daruma"), 1500, M(Souvenir), false, TEXT("souvenir"), nullptr,
		TEXT("Tô một mắt khi ước, tô mắt còn lại khi điều ước thành sự thật."), false);
	Add(TEXT("dog_keychain"), TEXT("Móc khóa chú chó trung thành"), 600, M(Souvenir), false, TEXT("souvenir"), nullptr,
		TEXT("Kỷ niệm điểm hẹn nổi tiếng nhất Shibuya."), false);
	Add(TEXT("tenugui"), TEXT("Khăn tenugui"), 900, M(Souvenir), false, TEXT("souvenir"), nullptr,
		TEXT("Khăn vải in hoa văn sóng biển truyền thống."), false);
	Add(TEXT("matcha_sweets"), TEXT("Hộp bánh vị trà xanh"), 1080, M(Souvenir), false, TEXT("souvenir"), nullptr,
		TEXT("Mở ra ăn thử một cái... rồi cái nữa. Còn để dành làm quà không đây?"));

	return List;
}

const FTokyoItem* TokyoData::FindItem(FName Id)
{
	for (const FTokyoItem& I : Items())
	{
		if (I.Id == Id)
		{
			return &I;
		}
	}
	return nullptr;
}

TArray<const FTokyoItem*> TokyoData::MenuItems(int32 Menu)
{
	TArray<const FTokyoItem*> Out;
	for (const FTokyoItem& I : Items())
	{
		if (I.Menus & M(Menu))
		{
			Out.Add(&I);
		}
	}
	return Out;
}

FString TokyoData::MenuTitle(int32 Menu)
{
	switch (Menu)
	{
	case TokyoMenu::KonbiniFood: return TEXT("Kệ đồ ăn");
	case TokyoMenu::KonbiniDrink: return TEXT("Tủ đồ uống");
	case TokyoMenu::KonbiniGoods: return TEXT("Quầy thu ngân: bưu thiếp, ô, khăn");
	case TokyoMenu::Ramen: return TEXT("Máy bán vé ăn (shokkenki)");
	case TokyoMenu::Teishoku: return TEXT("Thực đơn quán cơm");
	case TokyoMenu::Sushi: return TEXT("Thực đơn sushi");
	case TokyoMenu::Cafe: return TEXT("Thực đơn quán cà phê");
	case TokyoMenu::Izakaya: return TEXT("Gọi món izakaya");
	case TokyoMenu::Souvenir: return TEXT("Quầy quà lưu niệm");
	case TokyoMenu::Vending: return TEXT("Máy bán nước tự động");
	default: return TEXT("Mua hàng");
	}
}

FString TokyoData::PlaceName(ETokyoPlace Place, int32 Sub)
{
	switch (Place)
	{
	case ETokyoPlace::Konbini: return TEXT("cửa hàng tiện lợi");
	case ETokyoPlace::Restaurant:
		return Sub == 1 ? TEXT("quán ramen") : (Sub == 2 ? TEXT("quán sushi") : TEXT("quán cơm"));
	case ETokyoPlace::Cafe: return TEXT("quán cà phê");
	case ETokyoPlace::Izakaya: return TEXT("quán nhậu izakaya");
	case ETokyoPlace::Karaoke: return TEXT("quán karaoke");
	case ETokyoPlace::Shop: return TEXT("cửa hàng lưu niệm");
	case ETokyoPlace::Bank: return TEXT("ngân hàng");
	case ETokyoPlace::Shrine: return TEXT("đền thờ");
	case ETokyoPlace::Station: return TEXT("nhà ga");
	case ETokyoPlace::Office: return TEXT("tòa văn phòng");
	case ETokyoPlace::Home: return TEXT("nhà dân");
	default: return TEXT("tòa nhà");
	}
}

FString TokyoData::PlaceTip(ETokyoPlace Place)
{
	switch (Place)
	{
	case ETokyoPlace::Konbini:
		return TEXT("Konbini mở 24/7: có đồ ăn nóng, ATM nhận thẻ nước ngoài, cả dịch vụ gửi đồ.");
	case ETokyoPlace::Restaurant:
		return TEXT("Nhiều quán bán vé ở máy trước cửa: chọn món, trả tiền, đưa vé cho đầu bếp.");
	case ETokyoPlace::Cafe:
		return TEXT("Ở Nhật không có lệ boa tiền. Để tiền thừa lại, nhân viên có khi còn chạy theo trả.");
	case ETokyoPlace::Izakaya:
		return TEXT("Izakaya thường mang ra món khai vị otōshi có tính phí, đó là phí ngồi bàn.");
	case ETokyoPlace::Karaoke:
		return TEXT("Karaoke tính tiền theo 30 phút mỗi người, gọi đồ uống bằng điện thoại trong phòng.");
	case ETokyoPlace::Shop:
		return TEXT("Du khách mua từ ¥5,000 trở lên có thể được miễn thuế, nhớ mang hộ chiếu.");
	case ETokyoPlace::Bank:
		return TEXT("Thẻ nước ngoài rút tiền dễ nhất ở ATM của konbini và bưu điện.");
	case ETokyoPlace::Shrine:
		return TEXT("Rửa tay ở bể temizuya, bỏ đồng xu, cúi chào 2 lần, vỗ tay 2 lần, cầu nguyện, cúi chào 1 lần.");
	case ETokyoPlace::Station:
		return TEXT("Ở Tokyo đứng bên trái thang cuốn. Trên tàu đừng nói chuyện điện thoại.");
	case ETokyoPlace::Office:
		return TEXT("Giờ cao điểm 8 đến 9 giờ sáng tàu rất đông, nên đi chơi sau 10 giờ.");
	case ETokyoPlace::Home:
		return TEXT("Cởi giày ở bậc genkan trước khi bước lên sàn. Không đi dép lên chiếu tatami.");
	default:
		return FString();
	}
}

static const TCHAR* GStreetTips[] =
{
	TEXT("Tokyo rất ít thùng rác công cộng: giữ rác lại và bỏ ở konbini."),
	TEXT("Ở Nhật xe chạy bên trái. Nhìn bên phải trước khi qua đường!"),
	TEXT("Người Nhật ít vừa đi vừa ăn. Mua xong thì đứng ăn cạnh cửa hàng."),
	TEXT("Máy bán nước có cả đồ nóng (nhãn đỏ) lẫn đồ lạnh (nhãn xanh)."),
	TEXT("Hòm thư màu đỏ: khe bên phải dành cho thư nhanh và thư quốc tế."),
	TEXT("Ở giao lộ Scramble, khi đèn đi bộ xanh thì mọi hướng cùng qua một lúc."),
	TEXT("Tượng chú chó Hachikō là điểm hẹn quen thuộc nhất Shibuya."),
	TEXT("Nhiều nơi chỉ nhận tiền mặt, luôn mang theo vài nghìn yên."),
};

FString TokyoData::StreetTip(int32 Index)
{
	const int32 N = UE_ARRAY_COUNT(GStreetTips);
	return GStreetTips[((Index % N) + N) % N];
}

int32 TokyoData::NumStreetTips()
{
	return UE_ARRAY_COUNT(GStreetTips);
}

const TArray<FTokyoFortune>& TokyoData::Fortunes()
{
	static TArray<FTokyoFortune> List;
	if (List.Num() == 0)
	{
		auto Add = [](const TCHAR* Rank, const TCHAR* Text, int32 Weight, bool bBad)
		{
			FTokyoFortune F;
			F.Rank = Rank;
			F.Text = Text;
			F.Weight = Weight;
			F.bBad = bBad;
			List.Add(F);
		};
		Add(TEXT("Đại cát (Daikichi)"), TEXT("Vận may rực rỡ! Chuyến đi suôn sẻ, sẽ có người tốt bụng chỉ đường cho bạn. Đồ thất lạc sẽ tìm thấy. Hãy mạnh dạn thử một món ăn lạ."), 16, false);
		Add(TEXT("Trung cát (Chūkichi)"), TEXT("Mọi việc khá thuận lợi. Rẽ vào một con hẻm nhỏ, bạn sẽ gặp điều thú vị. Sức khỏe tốt, nhớ uống đủ nước."), 18, false);
		Add(TEXT("Tiểu cát (Shōkichi)"), TEXT("May mắn nhỏ mà bền. Một bữa ăn ngon đang chờ ở rất gần. Đừng vội vàng khi đổi tàu."), 18, false);
		Add(TEXT("Cát (Kichi)"), TEXT("Bình an. Giữ ví cẩn thận, xếp hàng đúng chỗ, mọi chuyện sẽ ổn."), 18, false);
		Add(TEXT("Bán cát (Hankichi)"), TEXT("Nửa may nửa không. Kế hoạch có thể thay đổi, nhưng điều bất ngờ sẽ thành kỷ niệm đẹp."), 10, false);
		Add(TEXT("Mạt cát (Suekichi)"), TEXT("May mắn đến muộn. Hôm nay hãy kiên nhẫn, ngày mai sẽ tốt hơn."), 10, false);
		Add(TEXT("Hung (Kyō)"), TEXT("Nên cẩn thận: dễ quên ô, dễ lạc đường. Hãy buộc quẻ này lên giá để gửi vận xui lại ở đền."), 8, true);
		Add(TEXT("Đại hung (Daikyō)"), TEXT("Hiếm lắm mới rút được! Người ta nói đã chạm đáy thì chỉ có đi lên. Buộc quẻ lại và mỉm cười nhé."), 2, true);
	}
	return List;
}

const TArray<FTokyoSong>& TokyoData::Songs()
{
	static TArray<FTokyoSong> List;
	if (List.Num() == 0)
	{
		auto Song = [](const TCHAR* Title, float Bpm, std::initializer_list<FTokyoSongLine> Lines)
		{
			FTokyoSong S;
			S.Title = Title;
			S.Bpm = Bpm;
			for (const FTokyoSongLine& L : Lines)
			{
				S.Lines.Add(L);
			}
			List.Add(S);
		};
		Song(TEXT("Đèn xanh Shibuya"), 108.f, {
			{ TEXT("Đèn xanh bật lên giữa ngã tư người"), TEXT("E4:1 G4:1 A4:1 G4:1 E4:1 D4:1 C4:2") },
			{ TEXT("Ngàn bước chân qua, mình cũng bước theo"), TEXT("D4:1 E4:1 G4:1 A4:1 C5:1 A4:1 G4:2") },
			{ TEXT("Tokyo ơi, đêm nay sáng quá"), TEXT("A4:1 C5:1 D5:2 C5:1 A4:1 G4:2") },
			{ TEXT("Cho mình hát thêm một bài nữa nha"), TEXT("E4:1 G4:1 A4:1 G4:1 E4:1 D4:1 C4:2") },
		});
		Song(TEXT("Chuyến tàu cuối"), 92.f, {
			{ TEXT("Chuyến tàu cuối rời ga lúc nửa đêm"), TEXT("A3:1 C4:1 D4:1 E4:1 G4:1 E4:1 D4:2") },
			{ TEXT("Gió đưa mùi ramen qua phố nhỏ"), TEXT("C4:1 D4:1 E4:1 G4:1 A4:2 G4:2") },
			{ TEXT("Thẻ IC còn đủ cho ngày mai"), TEXT("A4:1 G4:1 E4:1 D4:1 E4:1 C4:1 D4:2") },
			{ TEXT("Hẹn gặp lại nhé, Shibuya"), TEXT("C4:1 A3:1 C4:1 D4:1 E4:2 A3:2") },
		});
		Song(TEXT("Hoa anh đào tháng Tư"), 84.f, {
			{ TEXT("Cánh hoa rơi trên vai người lữ khách"), TEXT("A4:1 B4:1 C5:2 B4:1 A4:1 F4:2") },
			{ TEXT("Đền nhỏ lặng im, chuông gió khẽ reo"), TEXT("E4:1 F4:1 A4:1 B4:1 A4:1 F4:1 E4:2") },
			{ TEXT("Rút một quẻ, mong điều tốt lành"), TEXT("A4:1 C5:1 B4:1 A4:1 F4:2 E4:2") },
			{ TEXT("Xuân Tokyo, nhớ mãi không quên"), TEXT("E4:1 F4:1 A4:1 F4:1 E4:2 E4:2") },
		});
	}
	return List;
}

const TArray<FTokyoJournalEntry>& TokyoData::Journal()
{
	static TArray<FTokyoJournalEntry> List;
	if (List.Num() == 0)
	{
		auto Add = [](const TCHAR* Key, const TCHAR* Label)
		{
			FTokyoJournalEntry E;
			E.Key = FName(Key);
			E.Label = Label;
			List.Add(E);
		};
		Add(TEXT("scramble"), TEXT("Băng qua giao lộ Scramble"));
		Add(TEXT("hachiko"), TEXT("Chụp ảnh cạnh tượng Hachikō"));
		Add(TEXT("konbini"), TEXT("Mua đồ ăn ở konbini"));
		Add(TEXT("vending"), TEXT("Mua nước ở máy bán hàng tự động"));
		Add(TEXT("ramen"), TEXT("Ăn một bữa ở quán Nhật"));
		Add(TEXT("cafe"), TEXT("Uống matcha latte"));
		Add(TEXT("izakaya"), TEXT("Nâng ly \"Kanpai!\" ở izakaya"));
		Add(TEXT("omikuji"), TEXT("Rút quẻ omikuji"));
		Add(TEXT("pray"), TEXT("Cầu nguyện đúng nghi thức ở đền"));
		Add(TEXT("karaoke"), TEXT("Hát một bài karaoke"));
		Add(TEXT("postcard"), TEXT("Gửi bưu thiếp về nhà"));
		Add(TEXT("souvenir"), TEXT("Mua quà lưu niệm"));
		Add(TEXT("iccard"), TEXT("Mua thẻ IC ở nhà ga"));
		Add(TEXT("night"), TEXT("Dạo phố Shibuya lúc đêm"));
		Add(TEXT("drive"), TEXT("Lái xe một vòng (nhớ đi bên trái!)"));
		Add(TEXT("rest"), TEXT("Nghỉ ngơi trên chiếu tatami"));
		Add(TEXT("stamps"), TEXT("Đóng đủ 6 con dấu"));
	}
	return List;
}

FString TokyoData::JournalLabel(FName Key)
{
	for (const FTokyoJournalEntry& E : Journal())
	{
		if (E.Key == Key)
		{
			return E.Label;
		}
	}
	return Key.ToString();
}

const TArray<FString>& TokyoData::StampNames()
{
	static TArray<FString> List;
	if (List.Num() == 0)
	{
		List.Add(TEXT("Giao lộ Scramble"));
		List.Add(TEXT("Tượng Hachikō"));
		List.Add(TEXT("Tượng Moyai"));
		List.Add(TEXT("Cổng phố Center Gai"));
		List.Add(TEXT("Dốc Dōgenzaka"));
		List.Add(TEXT("Đền Konnō Hachimangū"));
	}
	return List;
}

FString TokyoData::Yen(int32 Amount)
{
	const bool bNeg = Amount < 0;
	FString Digits = FString::FromInt(FMath::Abs(Amount));
	FString Out;
	int32 Count = 0;
	for (int32 i = Digits.Len() - 1; i >= 0; --i)
	{
		Out.InsertAt(0, Digits[i]);
		if (++Count % 3 == 0 && i > 0)
		{
			Out.InsertAt(0, TEXT(','));
		}
	}
	return FString(bNeg ? TEXT("-¥") : TEXT("¥")) + Out;
}

TArray<FTokyoNote> TokyoData::ParseTune(const FString& Tune, float Bpm)
{
	TArray<FTokyoNote> Notes;
	TArray<FString> Tokens;
	Tune.ParseIntoArrayWS(Tokens);
	const float Beat = 60.f / FMath::Max(Bpm, 1.f);
	for (const FString& Tok : Tokens)
	{
		FString Name, Len;
		if (!Tok.Split(TEXT(":"), &Name, &Len))
		{
			Name = Tok;
			Len = TEXT("1");
		}
		FTokyoNote N;
		N.Seconds = FCString::Atof(*Len) * Beat;
		if (Name.Len() == 0 || Name[0] == TEXT('R'))
		{
			N.Freq = 0.f;
		}
		else if (Name[0] == TEXT('X'))
		{
			N.Freq = -1.f;
		}
		else
		{
			static const int32 Semis[] = { 9, 11, 0, 2, 4, 5, 7 }; // A B C D E F G
			const TCHAR L = FChar::ToUpper(Name[0]);
			if (L < TEXT('A') || L > TEXT('G'))
			{
				continue;
			}
			int32 Semi = Semis[L - TEXT('A')];
			int32 Pos = 1;
			if (Pos < Name.Len() && Name[Pos] == TEXT('#')) { ++Semi; ++Pos; }
			else if (Pos < Name.Len() && Name[Pos] == TEXT('b')) { --Semi; ++Pos; }
			const int32 Octave = Pos < Name.Len() ? FCString::Atoi(*Name.Mid(Pos)) : 4;
			const int32 Midi = 12 * (Octave + 1) + Semi;
			N.Freq = 440.f * FMath::Pow(2.f, (Midi - 69) / 12.f);
		}
		Notes.Add(N);
	}
	return Notes;
}
