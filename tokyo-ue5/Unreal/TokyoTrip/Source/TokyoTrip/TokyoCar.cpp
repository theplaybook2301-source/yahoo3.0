#include "TokyoCar.h"
#include "TokyoTrip.h"
#include "TokyoPlayerController.h"
#include "ChaosWheeledVehicleMovementComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimInstance.h"
#include "GameFramework/SpringArmComponent.h"
#include "Camera/CameraComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "InputAction.h"
#include "InputModifiers.h"
#include "Engine/LocalPlayer.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "TokyoDayNight.h"

UTokyoWheelFront::UTokyoWheelFront()
{
	AxleType = EAxleType::Front;
	bAffectedBySteering = true;
	MaxSteerAngle = 38.f;
	WheelRadius = 35.f;
	WheelWidth = 22.f;
	FrictionForceMultiplier = 3.f;
	MaxBrakeTorque = 4500.f;
	bAffectedByHandbrake = false;
	bAffectedByEngine = false;
}

UTokyoWheelRear::UTokyoWheelRear()
{
	AxleType = EAxleType::Rear;
	bAffectedBySteering = false;
	WheelRadius = 35.f;
	WheelWidth = 22.f;
	FrictionForceMultiplier = 3.f;
	MaxBrakeTorque = 4500.f;
	MaxHandBrakeTorque = 6000.f;
	bAffectedByHandbrake = true;
	bAffectedByEngine = true;
}

ATokyoCar::ATokyoCar()
{
	PrimaryActorTick.bCanEverTick = true;

	ChaseArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("ChaseArm"));
	ChaseArm->SetupAttachment(GetMesh());
	ChaseArm->TargetArmLength = 650.f;
	ChaseArm->SocketOffset = FVector(0.f, 0.f, 120.f);
	ChaseArm->SetRelativeRotation(FRotator(-12.f, 0.f, 0.f));
	ChaseArm->bInheritPitch = false;
	ChaseArm->bInheritRoll = false;
	ChaseArm->bEnableCameraRotationLag = true;
	ChaseArm->CameraRotationLagSpeed = 4.f;

	ChaseCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("ChaseCamera"));
	ChaseCamera->SetupAttachment(ChaseArm, USpringArmComponent::SocketName);
	ChaseCamera->bUsePawnControlRotation = false;
	ChaseCamera->SetFieldOfView(80.f);

	CabinCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("CabinCamera"));
	CabinCamera->SetupAttachment(GetMesh());
	CabinCamera->SetRelativeLocation(CabinOffset);
	CabinCamera->bUsePawnControlRotation = false;
	CabinCamera->SetFieldOfView(90.f);
	CabinCamera->SetAutoActivate(false);

	// Den pha LED (chi bat khi troi toi va co nguoi lai) va den hau/den phanh do.
	HeadLeft = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadLeft"));
	HeadRight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadRight"));
	for (USpotLightComponent* H : { HeadLeft.Get(), HeadRight.Get() })
	{
		H->SetupAttachment(GetMesh());
		H->IntensityUnits = ELightUnits::Lumens;
		H->Intensity = 0.f;
		H->InnerConeAngle = 12.f;
		H->OuterConeAngle = 32.f;
		H->AttenuationRadius = 5000.f;
		H->SourceRadius = 6.f;
		H->LightColor = FColor(255, 247, 235);
		H->VolumetricScatteringIntensity = 1.5f;
		H->SetRelativeRotation(FRotator(-3.f, 0.f, 0.f));
		H->SetVisibility(false);
	}
	TailLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("TailLight"));
	TailLight->SetupAttachment(GetMesh());
	TailLight->IntensityUnits = ELightUnits::Lumens;
	TailLight->Intensity = 0.f;
	TailLight->AttenuationRadius = 600.f;
	TailLight->SourceRadius = 20.f;
	TailLight->LightColor = FColor(255, 10, 5);
	TailLight->SetCastShadows(false);
	TailLight->SetVisibility(false);

	PaintMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Tokyo/Materials/M_TokyoCarPaint.M_TokyoCarPaint")));

	UChaosWheeledVehicleMovementComponent* Move = CastChecked<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	Move->ChassisHeight = 144.f;
	Move->DragCoefficient = 0.31f;
	Move->Mass = 1300.f;

	Move->WheelSetups.SetNum(4);
	Move->WheelSetups[0].WheelClass = UTokyoWheelFront::StaticClass();
	Move->WheelSetups[0].BoneName = FName(TEXT("Phys_Wheel_FL"));
	Move->WheelSetups[1].WheelClass = UTokyoWheelFront::StaticClass();
	Move->WheelSetups[1].BoneName = FName(TEXT("Phys_Wheel_FR"));
	Move->WheelSetups[2].WheelClass = UTokyoWheelRear::StaticClass();
	Move->WheelSetups[2].BoneName = FName(TEXT("Phys_Wheel_BL"));
	Move->WheelSetups[3].WheelClass = UTokyoWheelRear::StaticClass();
	Move->WheelSetups[3].BoneName = FName(TEXT("Phys_Wheel_BR"));

	Move->EngineSetup.MaxTorque = 500.f;
	Move->EngineSetup.MaxRPM = 6500.f;
	Move->EngineSetup.EngineIdleRPM = 900.f;
	Move->EngineSetup.EngineBrakeEffect = 0.2f;
	Move->EngineSetup.EngineRevUpMOI = 5.f;
	Move->EngineSetup.EngineRevDownRate = 600.f;

	Move->TransmissionSetup.bUseAutomaticGears = true;
	Move->TransmissionSetup.bUseAutoReverse = true;
	Move->TransmissionSetup.FinalRatio = 3.2f;
	Move->TransmissionSetup.ChangeUpRPM = 5500.f;
	Move->TransmissionSetup.ChangeDownRPM = 2000.f;
	Move->TransmissionSetup.GearChangeTime = 0.2f;
	Move->TransmissionSetup.TransmissionEfficiency = 0.9f;
	Move->TransmissionSetup.ForwardGearRatios.SetNum(5);
	Move->TransmissionSetup.ForwardGearRatios[0] = 4.25f;
	Move->TransmissionSetup.ForwardGearRatios[1] = 2.52f;
	Move->TransmissionSetup.ForwardGearRatios[2] = 1.66f;
	Move->TransmissionSetup.ForwardGearRatios[3] = 1.22f;
	Move->TransmissionSetup.ForwardGearRatios[4] = 1.0f;
	Move->TransmissionSetup.ReverseGearRatios.SetNum(1);
	Move->TransmissionSetup.ReverseGearRatios[0] = 4.04f;

	Move->SteeringSetup.SteeringType = ESteeringType::Ackermann;
	Move->SteeringSetup.AngleRatio = 0.7f;
}

bool ATokyoCar::HasCarMesh() const
{
	return GetMesh() && GetMesh()->GetSkeletalMeshAsset() != nullptr;
}

void ATokyoCar::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	bSetupDone = false;
	ApplyCarSetup();
}

void ATokyoCar::BeginPlay()
{
	Super::BeginPlay();
	ApplyCarSetup();
	SetCabinView(false);
	GetVehicleMovementComponent()->SetHandbrakeInput(true);
}

void ATokyoCar::ApplyCarSetup()
{
	if (bSetupDone)
	{
		return;
	}
	USkeletalMeshComponent* SkMesh = GetMesh();
	bool bChanged = false;
	if (!CarMesh.IsNull())
	{
		if (USkeletalMesh* Asset = CarMesh.LoadSynchronous())
		{
			if (SkMesh->GetSkeletalMeshAsset() != Asset)
			{
				SkMesh->SetSkeletalMeshAsset(Asset);
				bChanged = true;
			}
		}
	}
	if (!CarAnimClass.IsNull())
	{
		if (UClass* Anim = CarAnimClass.LoadSynchronous())
		{
			SkMesh->SetAnimInstanceClass(Anim);
		}
	}
	if (!HasCarMesh())
	{
		UE_LOG(LogTokyo, Warning, TEXT("%s chua co mo hinh xe: them goi Vehicle roi chay lai tokyo_import.py"), *GetName());
		return;
	}
	AssignWheelBones();
	ApplyPaint();
	PlaceLamps();
	CabinCamera->SetRelativeLocation(CabinOffset);
	if (bChanged || !GetVehicleMovementComponent()->HasValidPhysicsState())
	{
		GetVehicleMovementComponent()->RecreatePhysicsState();
	}
	bSetupDone = true;
}

void ATokyoCar::AssignWheelBones()
{
	UChaosWheeledVehicleMovementComponent* Move = Cast<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	USkeletalMeshComponent* SkMesh = GetMesh();
	if (!Move || !SkMesh || Move->WheelSetups.Num() != 4)
	{
		return;
	}
	bool bAllFound = true;
	for (const FChaosWheelSetup& W : Move->WheelSetups)
	{
		bAllFound &= SkMesh->GetBoneIndex(W.BoneName) != INDEX_NONE;
	}
	if (bAllFound)
	{
		return;
	}
	// Mo hinh khac goi Vehicle: tim cac xuong co chu "wheel" va xep theo vi tri truoc/sau, trai/phai.
	TArray<FName> Wheels;
	for (int32 i = 0; i < SkMesh->GetNumBones(); ++i)
	{
		const FName Bone = SkMesh->GetBoneName(i);
		if (Bone.ToString().Contains(TEXT("wheel"), ESearchCase::IgnoreCase))
		{
			Wheels.Add(Bone);
		}
	}
	if (Wheels.Num() < 4)
	{
		UE_LOG(LogTokyo, Warning, TEXT("%s: khong tim thay 4 xuong banh xe"), *GetName());
		return;
	}
	auto Pos = [SkMesh](FName Bone) { return SkMesh->GetBoneLocation(Bone, EBoneSpaces::ComponentSpace); };
	Wheels.Sort([&Pos](const FName& A, const FName& B) { return Pos(A).X > Pos(B).X; });
	TArray<FName> Front = { Wheels[0], Wheels[1] };
	TArray<FName> Rear = { Wheels[Wheels.Num() - 2], Wheels[Wheels.Num() - 1] };
	auto LeftFirst = [&Pos](TArray<FName>& Pair) { if (Pos(Pair[0]).Y > Pos(Pair[1]).Y) { Pair.Swap(0, 1); } };
	LeftFirst(Front);
	LeftFirst(Rear);
	Move->WheelSetups[0].BoneName = Front[0];
	Move->WheelSetups[1].BoneName = Front[1];
	Move->WheelSetups[2].BoneName = Rear[0];
	Move->WheelSetups[3].BoneName = Rear[1];
	UE_LOG(LogTokyo, Log, TEXT("%s: banh xe %s %s %s %s"), *GetName(), *Front[0].ToString(), *Front[1].ToString(),
		*Rear[0].ToString(), *Rear[1].ToString());
}

void ATokyoCar::ApplyPaint()
{
	USkeletalMeshComponent* SkMesh = GetMesh();
	UMaterialInterface* Base = PaintMaterial.LoadSynchronous();
	if (!SkMesh || !Base)
	{
		return;
	}
	// Chi thay slot than xe; giu kinh, den, lop, mam, noi that cua mo hinh goc.
	static const TCHAR* Want[] = { TEXT("body"), TEXT("paint"), TEXT("exterior"), TEXT("carpaint"), TEXT("shell") };
	static const TCHAR* Skip[] = { TEXT("glass"), TEXT("window"), TEXT("light"), TEXT("lamp"), TEXT("tire"), TEXT("tyre"),
		TEXT("wheel"), TEXT("rim"), TEXT("interior"), TEXT("chrome"), TEXT("brake"), TEXT("caliper"), TEXT("plate"),
		TEXT("grill"), TEXT("mirror"), TEXT("seat"), TEXT("dash"), TEXT("rubber"), TEXT("emissive") };
	const TArray<FName> Slots = SkMesh->GetMaterialSlotNames();
	UMaterialInstanceDynamic* MID = nullptr;
	FString Applied;
	for (int32 i = 0; i < SkMesh->GetNumMaterials(); ++i)
	{
		const UMaterialInterface* Current = SkMesh->GetMaterial(i);
		const FString Key = ((Slots.IsValidIndex(i) ? Slots[i].ToString() : FString()) + TEXT(" ") +
			(Current ? Current->GetName() : FString())).ToLower();
		bool bWant = false;
		for (const TCHAR* W : Want)
		{
			bWant |= Key.Contains(W);
		}
		for (const TCHAR* S : Skip)
		{
			bWant &= !Key.Contains(S);
		}
		if (!bWant)
		{
			continue;
		}
		if (!MID)
		{
			MID = UMaterialInstanceDynamic::Create(Base, this);
			MID->SetVectorParameterValue(TEXT("PaintColor"), PaintColor);
			MID->SetScalarParameterValue(TEXT("Metallic"), PaintMetallic);
			MID->SetScalarParameterValue(TEXT("PaintRough"), FMath::Lerp(0.45f, 0.3f, PaintMetallic));
			MID->SetScalarParameterValue(TEXT("FlakeAmount"), PaintMetallic > 0.3f ? 0.7f : 0.15f);
			MID->SetScalarParameterValue(TEXT("ClearCoat"), 1.f);
			MID->SetScalarParameterValue(TEXT("CoatRough"), 0.025f);
		}
		SkMesh->SetMaterial(i, MID);
		Applied += Key + TEXT("; ");
	}
	if (Applied.IsEmpty())
	{
		UE_LOG(LogTokyo, Log, TEXT("%s: khong tim thay slot than xe de son (giu vat lieu goc)"), *GetName());
	}
	else
	{
		UE_LOG(LogTokyo, Log, TEXT("%s: son clear coat cho %s"), *GetName(), *Applied);
	}
}

void ATokyoCar::PlaceLamps()
{
	const USkeletalMeshComponent* SkMesh = GetMesh();
	const USkeletalMesh* Asset = SkMesh ? SkMesh->GetSkeletalMeshAsset() : nullptr;
	if (!Asset)
	{
		return;
	}
	const FBoxSphereBounds B = Asset->GetBounds();
	const FVector Lo = B.Origin - B.BoxExtent;
	const FVector Hi = B.Origin + B.BoxExtent;
	const double Height = Hi.Z - Lo.Z;
	const double HalfWidth = B.BoxExtent.Y;
	HeadLeft->SetRelativeLocation(FVector(Hi.X - 12.0, -HalfWidth * 0.68, Lo.Z + Height * 0.45));
	HeadRight->SetRelativeLocation(FVector(Hi.X - 12.0, HalfWidth * 0.68, Lo.Z + Height * 0.45));
	TailLight->SetRelativeLocation(FVector(Lo.X + 8.0, 0.0, Lo.Z + Height * 0.55));
}

void ATokyoCar::UpdateLamps()
{
	const ATokyoDayNight* DN = ATokyoDayNight::Get(this);
	const float Night = DN ? DN->GetNight() : 0.f;
	const bool bDriven = IsPlayerControlled() && !(DN && DN->IsIndoor());
	const float On = bDriven ? FMath::SmoothStep(0.2f, 0.5f, Night) : 0.f;
	const bool bHeads = On > 0.01f;
	for (USpotLightComponent* H : { HeadLeft.Get(), HeadRight.Get() })
	{
		if (H->IsVisible() != bHeads)
		{
			H->SetVisibility(bHeads);
		}
		if (bHeads)
		{
			H->SetIntensity(HeadlightLumens * On);
		}
	}
	const float Tail = bDriven ? 60.f * On + 220.f * BrakeLamp : 0.f;
	const bool bTail = Tail > 0.5f;
	if (TailLight->IsVisible() != bTail)
	{
		TailLight->SetVisibility(bTail);
	}
	if (bTail)
	{
		TailLight->SetIntensity(Tail);
	}
}

float ATokyoCar::GetSpeedKmh() const
{
	return FMath::Abs(GetVehicleMovementComponent()->GetForwardSpeed()) * 0.036f;
}

void ATokyoCar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bCabinView)
	{
		CabinCamera->SetRelativeRotation(CabinLook);
	}
	else
	{
		// Tu tu dua goc nhin chuot ve sau xe.
		CabinLook = FMath::RInterpTo(CabinLook, FRotator::ZeroRotator, DeltaSeconds, 1.5f);
		ChaseArm->SetRelativeRotation(FRotator(-12.f + CabinLook.Pitch, CabinLook.Yaw, 0.f));
	}
	UpdateLamps();
}

// ------------------------------------------------------------------ tuong tac

bool ATokyoCar::GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const
{
	if (!HasCarMesh())
	{
		return false;
	}
	OutUse.Kind = ETokyoUseKind::Car;
	OutUse.Prompt = TEXT("Lái xe");
	return true;
}

void ATokyoCar::DoUse(ATokyoPlayerController* PC, const FTokyoUse& Use)
{
	if (PC)
	{
		PC->EnterCar(this);
	}
}

void ATokyoCar::UnPossessed()
{
	Super::UnPossessed();
	BrakeLamp = 0.f;
	if (UChaosVehicleMovementComponent* Move = GetVehicleMovementComponent())
	{
		Move->SetThrottleInput(0.f);
		Move->SetBrakeInput(0.f);
		Move->SetSteeringInput(0.f);
		Move->SetHandbrakeInput(true);
	}
	SetCabinView(false);
}

// ------------------------------------------------------------------ input

UInputAction* ATokyoCar::NewAction(EInputActionValueType Type)
{
	UInputAction* Action = NewObject<UInputAction>(this);
	Action->ValueType = Type;
	return Action;
}

void ATokyoCar::BuildInput()
{
	if (Mapping)
	{
		return;
	}
	Mapping = NewObject<UInputMappingContext>(this);

	ThrottleAction = NewAction(EInputActionValueType::Axis1D);
	Mapping->MapKey(ThrottleAction, EKeys::W);
	Mapping->MapKey(ThrottleAction, EKeys::Up);
	Mapping->MapKey(ThrottleAction, EKeys::Gamepad_RightTriggerAxis);

	BrakeAction = NewAction(EInputActionValueType::Axis1D);
	Mapping->MapKey(BrakeAction, EKeys::S);
	Mapping->MapKey(BrakeAction, EKeys::Down);
	Mapping->MapKey(BrakeAction, EKeys::Gamepad_LeftTriggerAxis);

	SteerAction = NewAction(EInputActionValueType::Axis1D);
	Mapping->MapKey(SteerAction, EKeys::D);
	Mapping->MapKey(SteerAction, EKeys::Right);
	Mapping->MapKey(SteerAction, EKeys::Gamepad_LeftX);
	{
		FEnhancedActionKeyMapping& A = Mapping->MapKey(SteerAction, EKeys::A);
		A.Modifiers.Add(NewObject<UInputModifierNegate>(this));
		FEnhancedActionKeyMapping& L = Mapping->MapKey(SteerAction, EKeys::Left);
		L.Modifiers.Add(NewObject<UInputModifierNegate>(this));
	}

	HandbrakeAction = NewAction(EInputActionValueType::Boolean);
	Mapping->MapKey(HandbrakeAction, EKeys::SpaceBar);
	Mapping->MapKey(HandbrakeAction, EKeys::Gamepad_FaceButton_Right);

	LookAction = NewAction(EInputActionValueType::Axis2D);
	Mapping->MapKey(LookAction, EKeys::Mouse2D);

	CameraAction = NewAction(EInputActionValueType::Boolean);
	Mapping->MapKey(CameraAction, EKeys::C);
	Mapping->MapKey(CameraAction, EKeys::Gamepad_FaceButton_Top);

	ExitAction = NewAction(EInputActionValueType::Boolean);
	Mapping->MapKey(ExitAction, EKeys::E);
	Mapping->MapKey(ExitAction, EKeys::Gamepad_FaceButton_Left);

	PhotoAction = NewAction(EInputActionValueType::Boolean);
	Mapping->MapKey(PhotoAction, EKeys::P);
}

void ATokyoCar::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	BuildInput();
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!Input)
	{
		return;
	}
	Input->BindAction(ThrottleAction, ETriggerEvent::Triggered, this, &ATokyoCar::OnThrottle);
	Input->BindAction(ThrottleAction, ETriggerEvent::Completed, this, &ATokyoCar::OnThrottleEnd);
	Input->BindAction(BrakeAction, ETriggerEvent::Triggered, this, &ATokyoCar::OnBrake);
	Input->BindAction(BrakeAction, ETriggerEvent::Completed, this, &ATokyoCar::OnBrakeEnd);
	Input->BindAction(SteerAction, ETriggerEvent::Triggered, this, &ATokyoCar::OnSteer);
	Input->BindAction(SteerAction, ETriggerEvent::Completed, this, &ATokyoCar::OnSteerEnd);
	Input->BindAction(HandbrakeAction, ETriggerEvent::Started, this, &ATokyoCar::OnHandbrake);
	Input->BindAction(HandbrakeAction, ETriggerEvent::Completed, this, &ATokyoCar::OnHandbrakeEnd);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &ATokyoCar::OnLook);
	Input->BindAction(CameraAction, ETriggerEvent::Started, this, &ATokyoCar::OnToggleCamera);
	Input->BindAction(ExitAction, ETriggerEvent::Started, this, &ATokyoCar::OnExit);
	Input->BindAction(PhotoAction, ETriggerEvent::Started, this, &ATokyoCar::OnPhoto);
}

void ATokyoCar::PawnClientRestart()
{
	BuildInput();
	Super::PawnClientRestart();
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (UEnhancedInputLocalPlayerSubsystem* Sub =
			ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			Sub->ClearAllMappings();
			Sub->AddMappingContext(Mapping, 0);
		}
	}
	GetVehicleMovementComponent()->SetHandbrakeInput(false);
	CabinLook = FRotator::ZeroRotator;
}

void ATokyoCar::OnThrottle(const FInputActionValue& Value)
{
	GetVehicleMovementComponent()->SetThrottleInput(Value.Get<float>());
}

void ATokyoCar::OnThrottleEnd()
{
	GetVehicleMovementComponent()->SetThrottleInput(0.f);
}

void ATokyoCar::OnBrake(const FInputActionValue& Value)
{
	BrakeLamp = FMath::Clamp(Value.Get<float>(), 0.f, 1.f);
	GetVehicleMovementComponent()->SetBrakeInput(Value.Get<float>());
}

void ATokyoCar::OnBrakeEnd()
{
	BrakeLamp = 0.f;
	GetVehicleMovementComponent()->SetBrakeInput(0.f);
}

void ATokyoCar::OnSteer(const FInputActionValue& Value)
{
	GetVehicleMovementComponent()->SetSteeringInput(Value.Get<float>());
}

void ATokyoCar::OnSteerEnd()
{
	GetVehicleMovementComponent()->SetSteeringInput(0.f);
}

void ATokyoCar::OnHandbrake()
{
	GetVehicleMovementComponent()->SetHandbrakeInput(true);
}

void ATokyoCar::OnHandbrakeEnd()
{
	GetVehicleMovementComponent()->SetHandbrakeInput(false);
}

void ATokyoCar::OnLook(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	CabinLook.Yaw = FMath::Clamp(CabinLook.Yaw + Axis.X * 2.5f, -120.f, 120.f);
	CabinLook.Pitch = FMath::Clamp(CabinLook.Pitch + Axis.Y * 2.5f, -40.f, 30.f);
}

void ATokyoCar::OnToggleCamera()
{
	SetCabinView(!bCabinView);
}

void ATokyoCar::SetCabinView(bool bCabin)
{
	bCabinView = bCabin;
	CabinLook = FRotator::ZeroRotator;
	CabinCamera->SetActive(bCabin);
	ChaseCamera->SetActive(!bCabin);
}

void ATokyoCar::OnExit()
{
	if (ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(GetController()))
	{
		if (GetSpeedKmh() > 8.f)
		{
			PC->Toast(TEXT("Dừng xe hẳn rồi mới xuống nhé (giữ S để phanh)."));
			return;
		}
		PC->ExitCar();
	}
}

void ATokyoCar::OnPhoto()
{
	if (ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(GetController()))
	{
		PC->TakePhoto();
	}
}
