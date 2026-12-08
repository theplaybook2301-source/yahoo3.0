// Giao dien ve bang Canvas: tam ngam, goi y [E], dong ho, vi tien, la ban chi con dau,
// thong bao, menu, nhat ky, tro giup, karaoke, toc do xe va dong ghi cong OpenStreetMap.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "Fonts/SlateFontInfo.h"
#include "TokyoHUD.generated.h"

class ATokyoPlayerController;
class UFont;

UCLASS()
class TOKYOTRIP_API ATokyoHUD : public AHUD
{
	GENERATED_BODY()

public:
	ATokyoHUD();

	virtual void DrawHUD() override;

	/** Font co dau tieng Viet (Roboto cua engine). */
	UPROPERTY(EditAnywhere, Category = "Tokyo")
	TObjectPtr<UFont> UIFont;

private:
	FSlateFontInfo Font(float Size, bool bBold = false) const;
	FVector2D Measure(const FString& Text, const FSlateFontInfo& InFont) const;
	FVector2D Text(const FString& Str, float X, float Y, float Size, const FLinearColor& Color, bool bBold = false,
		float AlignX = 0.f, bool bShadow = true);
	TArray<FString> Wrap(const FString& Str, const FSlateFontInfo& InFont, float MaxWidth) const;
	void Panel(float X, float Y, float W, float H, float Alpha = 0.78f);
	void Frame(float X, float Y, float W, float H, const FLinearColor& Color, float Thick);

	void DrawCrosshair(ATokyoPlayerController* PC);
	void DrawStatus(ATokyoPlayerController* PC);
	void DrawCompass(ATokyoPlayerController* PC);
	void DrawToasts(ATokyoPlayerController* PC);
	void DrawMenu(ATokyoPlayerController* PC);
	void DrawInfo(ATokyoPlayerController* PC);
	void DrawJournal(ATokyoPlayerController* PC);
	void DrawHelp(ATokyoPlayerController* PC);
	void DrawKaraoke(ATokyoPlayerController* PC);
	void DrawDriving(ATokyoPlayerController* PC);
	void DrawStampBanner(ATokyoPlayerController* PC);
	void DrawCredits();

	float U = 1.f; // he so co chu theo chieu cao man hinh (1080p = 1)
	float SW = 1920.f;
	float SH = 1080.f;
};
