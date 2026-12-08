#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "TokyoSaveGame.generated.h"

/** Luu chuyen di: vi tien, tui do, so dong dau, nhat ky, gio trong ngay, vi tri. */
UCLASS()
class TOKYOTRIP_API UTokyoSaveGame : public USaveGame
{
	GENERATED_BODY()

public:
	UPROPERTY() int32 Version = 1;
	UPROPERTY() int32 Yen = 0;
	UPROPERTY() int32 CardYen = 0;
	UPROPERTY() int32 ICYen = 0;
	UPROPERTY() bool bHasIC = false;
	UPROPERTY() TMap<FName, int32> Bag;
	UPROPERTY() int32 StampMask = 0;
	UPROPERTY() TArray<FName> Done;
	UPROPERTY() int32 Photos = 0;
	UPROPERTY() int32 PostcardsSent = 0;
	UPROPERTY() int32 Fortunes = 0;
	UPROPERTY() int32 Day = 1;
	UPROPERTY() float Hour = 9.5f;
	UPROPERTY() bool bHasLocation = false;
	UPROPERTY() FVector Location = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
};
