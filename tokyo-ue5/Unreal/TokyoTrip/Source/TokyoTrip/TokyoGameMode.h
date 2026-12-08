// Che do choi: nhan vat di bo goc nhin thu nhat, PlayerController du lich va HUD.
// Neu level chua co ATokyoCity / ATokyoDayNight thi tu sinh ra (de mo level trong cung chay duoc).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "TokyoGameMode.generated.h"

UCLASS()
class TOKYOTRIP_API ATokyoGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ATokyoGameMode();

	virtual void StartPlay() override;
};
