// Nguoi di bo goc nhin thu nhat. Phim bam tao bang code (Enhanced Input) nen khong can asset input.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "InputActionValue.h"
#include "TokyoCharacter.generated.h"

class UCameraComponent;
class USpotLightComponent;
class UPhysicsHandleComponent;
class UInputAction;
class UInputMappingContext;
class ATokyoPlayerController;

UCLASS()
class TOKYOTRIP_API ATokyoCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ATokyoCharacter();

	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void PawnClientRestart() override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo")
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo")
	TObjectPtr<USpotLightComponent> Flashlight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo")
	TObjectPtr<UPhysicsHandleComponent> Grabber;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo") float WalkSpeed = 260.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo") float RunSpeed = 650.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo") float MouseSensitivity = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo") float ReachDistance = 320.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo") float ThrowSpeed = 1400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo") float MaxLiftKg = 60.f;

	/** Nhip buoc dau nhe khi di/chay va rung tay rat nhe (camera cam tay tu nhien). 0 = tat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") float HeadBob = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") float HandShake = 1.f;

	/** Lam muot chuot (giay); 0 = khong lam muot. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") float LookSmoothing = 0.025f;

	/** Do sau truong anh lien tuc khi choi (kieu phim, mat nguoi khong thay mo nhu vay). Mac dinh tat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") bool bAutoFocus = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") float FocusFStop = 2.8f;

	/** Khi bam P chup anh: lay net vao vat o tam man hinh va mo phong do sau truong anh cua may anh that
	 *  (khau PhotoFStop) trong khung hinh duoc chup. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") bool bPhotoDepthOfField = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera") float PhotoFStop = 2.8f;

	void DropHeld();
	bool IsHolding() const;
	void SetFlashlight(bool bOn);
	bool IsFlashlightOn() const;

private:
	void BuildInput();
	UInputAction* NewAction(EInputActionValueType Type);
	void MapKey(UInputAction* Action, const FKey& Key, bool bNegate = false, bool bSwizzle = false);
	ATokyoPlayerController* TokyoPC() const;
	void UpdateFocus();
	void UpdateHeld();
	void UpdateCameraFeel(float DeltaSeconds);
	void ApplyLook(float DeltaSeconds);

	void OnMove(const FInputActionValue& Value);
	void OnLook(const FInputActionValue& Value);
	void OnLookStick(const FInputActionValue& Value);
	void OnJump();
	void OnJumpEnd();
	void OnSprintStart();
	void OnSprintEnd();
	void OnUse();
	void OnFlashlight();
	void OnPhoto();
	void OnGrab();
	void OnThrow();
	void OnBag();
	void OnJournal();
	void OnHelp();
	void OnMenuUp();
	void OnMenuDown();
	void OnCancel();
	void OnSkipHour();
	void OnWeather();
	void OnTimePreset();
	void OnGraphics();
	float TraceFocusDistance() const;
	void ApplyDepthOfField(bool bOn, float FStop);

	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY(Transient) TObjectPtr<UInputAction> MoveAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> LookAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> LookStickAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> JumpAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> SprintAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> UseAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> FlashAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> PhotoAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> GrabAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> ThrowAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> BagAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> JournalAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> HelpAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> UpAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> DownAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> CancelAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> HourAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> WeatherAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> TimePresetAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> GraphicsAction;

	float HoldDistance = 160.f;
	float MenuNavCooldown = 0.f;
	FVector2D PendingLook = FVector2D::ZeroVector;
	float BobPhase = 0.f;
	float BobBlend = 0.f;
	float ShakeTime = 0.f;
	float FocusDistance = 1500.f;
	float FocusTarget = 1500.f;
	float FocusTimer = 0.f;
	float PhotoDofTime = 0.f;
};
