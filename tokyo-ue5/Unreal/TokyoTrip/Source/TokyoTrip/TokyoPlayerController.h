// Dieu khien nguoi choi: menu mua hang, thong bao, vao/ra nha, len/xuong xe,
// cac hoat dong du lich (omikuji, cau nguyen, karaoke, ATM...) va am thanh tu tong hop.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "TokyoData.h"
#include "TokyoUsable.h"
#include "TokyoPlayerController.generated.h"

class UTravelComponent;
class ATokyoCharacter;
class ATokyoCar;
class ATokyoInterior;
class UAudioComponent;

struct FTokyoMenuState
{
	bool bOpen = false;
	bool bKeepOpen = false;
	FString Title;
	FString Footer;
	TArray<FString> Options;
	int32 Selected = 0;
	TFunction<void(int32)> OnPick;
};

struct FTokyoToast
{
	FString Text;
	FLinearColor Color = FLinearColor::White;
	float Age = 0.f;
};

enum class ETokyoPanel : uint8
{
	None,
	Journal,
	Help,
	Info
};

struct FTokyoKaraoke
{
	bool bActive = false;
	int32 Song = 0;
	float Time = 0.f;
	float Length = 0.f;
	TArray<float> NoteTimes;  // thoi diem bat dau tung not (giay)
	TArray<uint8> NoteState;  // 0 chua toi, 1 trung, 2 truot
	TArray<float> LineStarts;
	int32 Hits = 0;
	float Feedback = 0.f;     // >0 vua trung, <0 vua truot
};

struct FTokyoSound
{
	TWeakObjectPtr<UAudioComponent> Component;
	double EndTime = 0.0;
};

UCLASS()
class TOKYOTRIP_API ATokyoPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	ATokyoPlayerController();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void OnPossess(APawn* InPawn) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo")
	TObjectPtr<UTravelComponent> Travel;

	// ---- trang thai giao dien (HUD doc) ----
	FTokyoMenuState Menu;
	TArray<FTokyoToast> Toasts;
	ETokyoPanel Panel = ETokyoPanel::None;
	FString InfoTitle;
	FString InfoBody;
	float FlashAlpha = 0.f;
	float FadeAlpha = 1.f;
	int32 HideHUDFrames = 0;
	FString StampBanner;
	float StampBannerTime = 0.f;
	FTokyoKaraoke Karaoke;
	FTokyoUse FocusUse;
	TWeakObjectPtr<AActor> FocusActor;

	void Toast(const FString& Text, FLinearColor Color = FLinearColor::White);
	void OpenMenu(const FString& Title, const TArray<FString>& Options, TFunction<void(int32)> OnPick,
		const FString& Footer = FString(), bool bKeepOpen = false);
	void CloseMenu();
	void ShowInfo(const FString& Title, const FString& Body);
	void TogglePanel(ETokyoPanel NewPanel);
	bool IsModal() const;
	void MenuMove(int32 Delta);
	void MenuConfirm();
	void MenuCancel();

	// ---- the gioi ----
	void SetFocus(AActor* Actor, const FTokyoUse& Use);
	void UseFocus();
	void EnterBuilding(const FTokyoDoor& Door);
	void ExitBuilding();
	void OpenElevator();
	bool IsIndoors() const { return Interior != nullptr; }
	ATokyoInterior* GetInterior() const { return Interior; }
	int32 GetFloor() const { return CurrentFloor; }
	const FTokyoDoor& GetCurrentDoor() const { return CurrentDoor; }
	void EnterCar(ATokyoCar* InCar);
	void ExitCar();
	bool IsDriving() const;
	ATokyoCar* GetCar() const { return Car; }
	ATokyoCharacter* GetWalker() const { return Walker; }
	FVector GetPlayerLocation() const;
	bool HasSavedLocation() const { return bLoaded && bHasSavedLocation; }

	// ---- hoat dong du lich ----
	void OpenShop(int32 MenuId);
	void OpenBag();
	void PostCard();
	void DrawOmikuji();
	void Pray();
	void Purify();
	void UseATM();
	void UseTicketMachine();
	void TapGate();
	void StartKaraoke();
	void KaraokeBeat();
	void StopKaraoke();
	void Rest();
	void TakePhoto();
	void CollectStamp(int32 Index);
	void SkipHour();
	void SaveNow();

	// ---- am thanh tu tong hop (khong can file am thanh) ----
	void PlayTune(const FString& Tune, float Bpm, float Volume = 0.2f);
	void PlayNotes(const TArray<FTokyoNote>& Notes, float Volume);

private:
	void EnsureLoaded();
	void BuySelected(int32 MenuId, int32 Index);
	void UseBagItem(FName Id);
	void UpdateKaraoke(float DeltaSeconds);
	void FinishKaraoke();
	void SpawnInterior(int32 Floor);
	void StopAllSounds();

	UPROPERTY(Transient) TObjectPtr<ATokyoCharacter> Walker;
	UPROPERTY(Transient) TObjectPtr<ATokyoCar> Car;
	UPROPERTY(Transient) TObjectPtr<ATokyoInterior> Interior;

	TArray<FTokyoSound> Sounds;
	TWeakObjectPtr<UAudioComponent> KaraokeSound;
	TArray<FName> BagIds;
	TSet<uint8> TipsShown;
	FTokyoDoor CurrentDoor;
	int32 CurrentFloor = 1;
	bool bPurified = false;
	bool bTriedLoad = false;
	bool bLoaded = false;
	bool bAppliedLocation = false;
	bool bHasSavedLocation = false;
	FVector SavedLocation = FVector::ZeroVector;
	float SavedYaw = 0.f;
	float AutoSaveTimer = 0.f;
	float TipTimer = 0.f;
	int32 TipIndex = 0;
	float DriveDistance = 0.f;
	FVector LastCarLocation = FVector::ZeroVector;
};
