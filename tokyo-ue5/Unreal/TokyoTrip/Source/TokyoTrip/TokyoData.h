// Du lieu tinh cua chuyen du lich: loai dia diem, mon hang, que omikuji, bai karaoke, nhat ky.
#pragma once

#include "CoreMinimal.h"
#include "TokyoData.generated.h"

/** Loai noi that khi vao mot toa nha (thu tu khop voi build_tiles.py). */
UENUM(BlueprintType)
enum class ETokyoPlace : uint8
{
	Konbini,
	Restaurant,
	Cafe,
	Izakaya,
	Karaoke,
	Shop,
	Bank,
	Shrine,
	Station,
	Office,
	Home
};

/** Nhung viec bam E duoc. */
UENUM(BlueprintType)
enum class ETokyoUseKind : uint8
{
	None,
	Door,
	ExitDoor,
	Elevator,
	Shop,
	Vending,
	PostBox,
	Omikuji,
	Offering,
	Purify,
	Karaoke,
	ATM,
	Ticket,
	Gate,
	Stamp,
	Bed,
	Car,
	Look
};

namespace TokyoMenu
{
	enum Type : int32
	{
		KonbiniFood,
		KonbiniDrink,
		KonbiniGoods,
		Ramen,
		Teishoku,
		Sushi,
		Cafe,
		Izakaya,
		Souvenir,
		Vending,
		Count
	};
}

/** Mot cua vao nha, doc tu shibuya_world.json. */
struct FTokyoDoor
{
	FVector Location = FVector::ZeroVector; // chan cua (cm)
	float Yaw = 0.f;                         // huong mat cua nhin ra pho
	ETokyoPlace Place = ETokyoPlace::Home;
	int32 Floors = 1;
	int32 Seed = 0;
	int32 Sub = 0;                           // kieu quan an: 0 com, 1 ramen, 2 sushi
	int32 Style = 0;                         // 0 cua chung (C++ ve khung + bien), 1 cua hang Center Gai (hinh hoc trong o ban do)

	FVector Outward() const { return FRotator(0.f, Yaw, 0.f).Vector(); }
};

struct FTokyoItem
{
	FName Id;
	FString Name;
	int32 Price = 0;
	uint32 Menus = 0;       // bit theo TokyoMenu
	bool bEatHere = false;  // an/uong ngay tai quan
	bool bConsumable = true;
	FName JournalOnBuy;
	FName JournalOnUse;
	FString UseText;
};

struct FTokyoFortune
{
	FString Rank;
	FString Text;
	int32 Weight = 1;
	bool bBad = false;
};

struct FTokyoSongLine
{
	FString Lyric;
	FString Tune; // vi du "E4:1 G4:1 A4:2"; R = nghi
};

struct FTokyoSong
{
	FString Title;
	float Bpm = 100.f;
	TArray<FTokyoSongLine> Lines;
};

struct FTokyoJournalEntry
{
	FName Key;
	FString Label;
};

/** Mot not nhac: Freq = 0 la nghi, Freq < 0 la tieng go (on trang). */
struct FTokyoNote
{
	float Freq = 0.f;
	float Seconds = 0.f;
};

namespace TokyoData
{
	TOKYOTRIP_API const TArray<FTokyoItem>& Items();
	TOKYOTRIP_API const FTokyoItem* FindItem(FName Id);
	TOKYOTRIP_API TArray<const FTokyoItem*> MenuItems(int32 Menu);
	TOKYOTRIP_API FString MenuTitle(int32 Menu);
	TOKYOTRIP_API FString PlaceName(ETokyoPlace Place, int32 Sub = 0);
	TOKYOTRIP_API FString PlaceTip(ETokyoPlace Place);
	TOKYOTRIP_API FString StreetTip(int32 Index);
	TOKYOTRIP_API int32 NumStreetTips();
	TOKYOTRIP_API const TArray<FTokyoFortune>& Fortunes();
	TOKYOTRIP_API const TArray<FTokyoSong>& Songs();
	TOKYOTRIP_API const TArray<FTokyoJournalEntry>& Journal();
	TOKYOTRIP_API FString JournalLabel(FName Key);
	TOKYOTRIP_API const TArray<FString>& StampNames();
	TOKYOTRIP_API FString Yen(int32 Amount);
	TOKYOTRIP_API TArray<FTokyoNote> ParseTune(const FString& Tune, float Bpm);
}
