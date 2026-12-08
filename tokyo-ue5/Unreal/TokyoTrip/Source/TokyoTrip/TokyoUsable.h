// Giao dien cho moi thu bam E duoc: cua, may ban nuoc, quay hang, xe...
#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "TokyoData.h"
#include "TokyoUsable.generated.h"

class ATokyoPlayerController;

struct FTokyoUse
{
	ETokyoUseKind Kind = ETokyoUseKind::None;
	int32 Index = INDEX_NONE; // chi so trong actor chu
	int32 Param = 0;
	FString Prompt;

	bool IsValid() const { return Kind != ETokyoUseKind::None; }
};

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UTokyoUsable : public UInterface
{
	GENERATED_BODY()
};

class TOKYOTRIP_API ITokyoUsable
{
	GENERATED_BODY()

public:
	/** Nguoi choi dang nhin vao Hit: tra ve viec co the lam (va dong chu goi y). */
	virtual bool GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const { return false; }

	/** Nguoi choi bam E. */
	virtual void DoUse(ATokyoPlayerController* PC, const FTokyoUse& Use) {}
};
