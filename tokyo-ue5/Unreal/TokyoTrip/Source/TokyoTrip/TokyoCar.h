// Xe lai duoc dua tren Chaos Vehicles. Mo hinh va banh xe lay tu goi Vehicle mien phi cua Unreal
// (tokyo_import.py tu tim va gan). Camera trong cabin (ben phai, xe Nhat) hoac sau xe.
#pragma once

#include "CoreMinimal.h"
#include "WheeledVehiclePawn.h"
#include "ChaosVehicleWheel.h"
#include "InputActionValue.h"
#include "TokyoUsable.h"
#include "TokyoCar.generated.h"

class USpringArmComponent;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class USpotLightComponent;
class UPointLightComponent;
class UMaterialInterface;

UCLASS()
class TOKYOTRIP_API UTokyoWheelFront : public UChaosVehicleWheel
{
	GENERATED_BODY()
public:
	UTokyoWheelFront();
};

UCLASS()
class TOKYOTRIP_API UTokyoWheelRear : public UChaosVehicleWheel
{
	GENERATED_BODY()
public:
	UTokyoWheelRear();
};

UCLASS()
class TOKYOTRIP_API ATokyoCar : public AWheeledVehiclePawn, public ITokyoUsable
{
	GENERATED_BODY()

public:
	ATokyoCar();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void PawnClientRestart() override;
	virtual void UnPossessed() override;

	virtual bool GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const override;
	virtual void DoUse(ATokyoPlayerController* PC, const FTokyoUse& Use) override;

	/** Skeletal mesh cua xe (vi du SKM_SportsCar trong goi Vehicle). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	TSoftObjectPtr<USkeletalMesh> CarMesh;

	/** Anim Blueprint quay banh xe (vi du ABP_SportsCar). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	TSoftClassPtr<UAnimInstance> CarAnimClass;

	/** Vi tri camera cabin so voi xe (cm). Y duong = ben phai, ghe lai xe Nhat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	FVector CabinOffset = FVector(-10.f, 36.f, 108.f);

	/** Son clear coat (M_TokyoCarPaint: lop son kim loai co vay nhu + lop bong trong suot) cho cac slot than xe. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	TSoftObjectPtr<UMaterialInterface> PaintMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	FLinearColor PaintColor = FLinearColor(0.35f, 0.015f, 0.02f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	float PaintMetallic = 0.6f;

	/** Quang thong moi den pha (lm) khi troi toi va co nguoi lai. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	float HeadlightLumens = 1400.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Car")
	TObjectPtr<USpotLightComponent> HeadLeft;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Car")
	TObjectPtr<USpotLightComponent> HeadRight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Car")
	TObjectPtr<UPointLightComponent> TailLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Car")
	TObjectPtr<USpringArmComponent> ChaseArm;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Car")
	TObjectPtr<UCameraComponent> ChaseCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Car")
	TObjectPtr<UCameraComponent> CabinCamera;

	float GetSpeedKmh() const;
	bool IsCabinView() const { return bCabinView; }
	bool HasCarMesh() const;

private:
	void ApplyCarSetup();
	void ApplyPaint();
	void PlaceLamps();
	void UpdateLamps();
	void AssignWheelBones();
	void SetCabinView(bool bCabin);
	UInputAction* NewAction(EInputActionValueType Type);
	void BuildInput();

	void OnThrottle(const FInputActionValue& Value);
	void OnThrottleEnd();
	void OnBrake(const FInputActionValue& Value);
	void OnBrakeEnd();
	void OnSteer(const FInputActionValue& Value);
	void OnSteerEnd();
	void OnHandbrake();
	void OnHandbrakeEnd();
	void OnLook(const FInputActionValue& Value);
	void OnToggleCamera();
	void OnExit();
	void OnPhoto();

	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY(Transient) TObjectPtr<UInputAction> ThrottleAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> BrakeAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> SteerAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> HandbrakeAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> LookAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> CameraAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> ExitAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> PhotoAction;

	bool bCabinView = false;
	bool bSetupDone = false;
	float BrakeLamp = 0.f;
	FRotator CabinLook = FRotator::ZeroRotator;
};
