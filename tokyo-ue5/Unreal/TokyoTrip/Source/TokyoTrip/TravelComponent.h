// Vi tien yen, tui do, so dong dau va nhat ky chuyen di. Gan vao PlayerController nen
// van con khi nguoi choi len xe.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TravelComponent.generated.h"

UCLASS(ClassGroup = (Tokyo), meta = (BlueprintSpawnableComponent))
class TOKYOTRIP_API UTravelComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UTravelComponent();

	static constexpr int32 NumStampSpots = 6;
	static FString SlotName() { return TEXT("TokyoTrip"); }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Travel") int32 Yen = 20000;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Travel") int32 CardYen = 80000;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Travel") int32 ICYen = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Travel") bool bHasIC = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel") TMap<FName, int32> Bag;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel") int32 StampMask = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel") TArray<FName> Done;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel") int32 Photos = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel") int32 PostcardsSent = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Travel") int32 Fortunes = 0;

	/** Tra tien. bAllowIC: cho phep cham the IC (konbini, may ban nuoc, nha ga). */
	bool Pay(int32 Amount, bool bAllowIC = false);
	bool CanAfford(int32 Amount, bool bAllowIC = false) const;
	FString LastPayment() const { return LastPayMethod; }

	void AddItem(FName Id, int32 Count = 1);
	bool TakeItem(FName Id, int32 Count = 1);
	int32 CountOf(FName Id) const;
	int32 TotalItems() const;

	bool HasStamp(int32 Index) const;
	bool AddStamp(int32 Index);
	int32 NumStamps() const;

	bool IsDone(FName Key) const;
	bool MarkDone(FName Key);
	int32 NumDone() const;

	void SaveTrip(int32 Day, float Hour, bool bHasLocation, const FVector& Location, float Yaw);
	bool LoadTrip(int32& OutDay, float& OutHour, bool& bOutHasLocation, FVector& OutLocation, float& OutYaw);
	void ResetTrip();

private:
	void Notify(const FString& Text, const FLinearColor& Color) const;
	FString LastPayMethod;
};
