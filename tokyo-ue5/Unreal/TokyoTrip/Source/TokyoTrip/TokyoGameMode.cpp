#include "TokyoGameMode.h"
#include "TokyoTrip.h"
#include "TokyoCharacter.h"
#include "TokyoPlayerController.h"
#include "TokyoHUD.h"
#include "TokyoCity.h"
#include "TokyoDayNight.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"

ATokyoGameMode::ATokyoGameMode()
{
	DefaultPawnClass = ATokyoCharacter::StaticClass();
	PlayerControllerClass = ATokyoPlayerController::StaticClass();
	HUDClass = ATokyoHUD::StaticClass();
}

void ATokyoGameMode::StartPlay()
{
	UWorld* World = GetWorld();
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (!ATokyoDayNight::Get(this))
	{
		UE_LOG(LogTokyo, Log, TEXT("Level chua co ATokyoDayNight: tu sinh."));
		World->SpawnActor<ATokyoDayNight>(ATokyoDayNight::StaticClass(), FTransform::Identity, Params);
	}
	if (!ATokyoCity::Get(this))
	{
		UE_LOG(LogTokyo, Log, TEXT("Level chua co ATokyoCity: tu sinh."));
		World->SpawnActor<ATokyoCity>(ATokyoCity::StaticClass(), FTransform::Identity, Params);
	}

	// BeginPlay cua moi actor (ke ca City vua sinh, doc shibuya_world.json) chay trong Super::StartPlay.
	Super::StartPlay();

	// Level khong co PlayerStart va chua co ban luu: dua nguoi choi toi diem xuat phat canh tuong Hachiko.
	bool bHasPlayerStart = false;
	for (TActorIterator<APlayerStart> It(World); It; ++It)
	{
		bHasPlayerStart = true;
		break;
	}
	const ATokyoCity* City = ATokyoCity::Get(this);
	if (bHasPlayerStart || !City || !City->IsLoaded())
	{
		return;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(It->Get());
		ATokyoCharacter* Walker = PC ? PC->GetWalker() : nullptr;
		if (!Walker || PC->HasSavedLocation())
		{
			continue;
		}
		Walker->SetActorLocation(City->GetSpawnLocation() + FVector(0.f, 0.f, 100.f), false, nullptr, ETeleportType::TeleportPhysics);
		PC->SetControlRotation(FRotator(0.f, City->GetSpawnYaw(), 0.f));
	}
}
