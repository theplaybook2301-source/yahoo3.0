#include "TravelComponent.h"
#include "TokyoData.h"
#include "TokyoSaveGame.h"
#include "TokyoPlayerController.h"
#include "Kismet/GameplayStatics.h"

UTravelComponent::UTravelComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

bool UTravelComponent::CanAfford(int32 Amount, bool bAllowIC) const
{
	return Yen >= Amount || (bAllowIC && bHasIC && ICYen >= Amount);
}

bool UTravelComponent::Pay(int32 Amount, bool bAllowIC)
{
	if (Amount <= 0)
	{
		LastPayMethod = TEXT("miễn phí");
		return true;
	}
	if (bAllowIC && bHasIC && ICYen >= Amount)
	{
		ICYen -= Amount;
		LastPayMethod = TEXT("thẻ IC");
		return true;
	}
	if (Yen >= Amount)
	{
		Yen -= Amount;
		LastPayMethod = TEXT("tiền mặt");
		return true;
	}
	Notify(FString::Printf(TEXT("Không đủ tiền (cần %s, còn %s). Rút thêm ở ATM của konbini hoặc ngân hàng."),
		*TokyoData::Yen(Amount), *TokyoData::Yen(Yen)), FLinearColor(1.f, 0.45f, 0.4f));
	return false;
}

void UTravelComponent::AddItem(FName Id, int32 Count)
{
	Bag.FindOrAdd(Id) += Count;
}

bool UTravelComponent::TakeItem(FName Id, int32 Count)
{
	int32* Have = Bag.Find(Id);
	if (!Have || *Have < Count)
	{
		return false;
	}
	*Have -= Count;
	if (*Have <= 0)
	{
		Bag.Remove(Id);
	}
	return true;
}

int32 UTravelComponent::CountOf(FName Id) const
{
	const int32* Have = Bag.Find(Id);
	return Have ? *Have : 0;
}

int32 UTravelComponent::TotalItems() const
{
	int32 Total = 0;
	for (const TPair<FName, int32>& P : Bag)
	{
		Total += P.Value;
	}
	return Total;
}

bool UTravelComponent::HasStamp(int32 Index) const
{
	return Index >= 0 && Index < NumStampSpots && (StampMask & (1 << Index)) != 0;
}

bool UTravelComponent::AddStamp(int32 Index)
{
	if (Index < 0 || Index >= NumStampSpots || HasStamp(Index))
	{
		return false;
	}
	StampMask |= (1 << Index);
	if (NumStamps() == NumStampSpots)
	{
		MarkDone(TEXT("stamps"));
	}
	return true;
}

int32 UTravelComponent::NumStamps() const
{
	int32 N = 0;
	for (int32 i = 0; i < NumStampSpots; ++i)
	{
		N += HasStamp(i) ? 1 : 0;
	}
	return N;
}

bool UTravelComponent::IsDone(FName Key) const
{
	return Done.Contains(Key);
}

bool UTravelComponent::MarkDone(FName Key)
{
	if (Key.IsNone() || Done.Contains(Key))
	{
		return false;
	}
	Done.Add(Key);
	Notify(FString::Printf(TEXT("Nhật ký: %s  (%d/%d)"), *TokyoData::JournalLabel(Key), NumDone(),
		TokyoData::Journal().Num()), FLinearColor(0.55f, 1.f, 0.6f));
	if (ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(GetOwner()))
	{
		PC->PlayTune(TEXT("C5:0.5 E5:0.5 G5:1"), 320.f, 0.15f);
	}
	return true;
}

int32 UTravelComponent::NumDone() const
{
	int32 N = 0;
	for (const FTokyoJournalEntry& E : TokyoData::Journal())
	{
		N += Done.Contains(E.Key) ? 1 : 0;
	}
	return N;
}

void UTravelComponent::SaveTrip(int32 Day, float Hour, bool bHasLocation, const FVector& Location, float Yaw)
{
	UTokyoSaveGame* S = Cast<UTokyoSaveGame>(UGameplayStatics::CreateSaveGameObject(UTokyoSaveGame::StaticClass()));
	if (!S)
	{
		return;
	}
	S->Yen = Yen;
	S->CardYen = CardYen;
	S->ICYen = ICYen;
	S->bHasIC = bHasIC;
	S->Bag = Bag;
	S->StampMask = StampMask;
	S->Done = Done;
	S->Photos = Photos;
	S->PostcardsSent = PostcardsSent;
	S->Fortunes = Fortunes;
	S->Day = Day;
	S->Hour = Hour;
	S->bHasLocation = bHasLocation;
	S->Location = Location;
	S->Yaw = Yaw;
	UGameplayStatics::SaveGameToSlot(S, SlotName(), 0);
}

bool UTravelComponent::LoadTrip(int32& OutDay, float& OutHour, bool& bOutHasLocation, FVector& OutLocation, float& OutYaw)
{
	if (!UGameplayStatics::DoesSaveGameExist(SlotName(), 0))
	{
		return false;
	}
	UTokyoSaveGame* S = Cast<UTokyoSaveGame>(UGameplayStatics::LoadGameFromSlot(SlotName(), 0));
	if (!S)
	{
		return false;
	}
	Yen = S->Yen;
	CardYen = S->CardYen;
	ICYen = S->ICYen;
	bHasIC = S->bHasIC;
	Bag = S->Bag;
	StampMask = S->StampMask;
	Done = S->Done;
	Photos = S->Photos;
	PostcardsSent = S->PostcardsSent;
	Fortunes = S->Fortunes;
	OutDay = S->Day;
	OutHour = S->Hour;
	bOutHasLocation = S->bHasLocation;
	OutLocation = S->Location;
	OutYaw = S->Yaw;
	return true;
}

void UTravelComponent::ResetTrip()
{
	Yen = 20000;
	CardYen = 80000;
	ICYen = 0;
	bHasIC = false;
	Bag.Reset();
	StampMask = 0;
	Done.Reset();
	Photos = 0;
	PostcardsSent = 0;
	Fortunes = 0;
	UGameplayStatics::DeleteGameInSlot(SlotName(), 0);
}

void UTravelComponent::Notify(const FString& Text, const FLinearColor& Color) const
{
	if (ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(GetOwner()))
	{
		PC->Toast(Text, Color);
	}
}
