#include "TokyoCharacter.h"
#include "TokyoTrip.h"
#include "TokyoPlayerController.h"
#include "TokyoUsable.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SpotLightComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "PhysicsEngine/PhysicsHandleComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "InputAction.h"
#include "InputModifiers.h"
#include "InputCoreTypes.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"

ATokyoCharacter::ATokyoCharacter()
{
	PrimaryActorTick.bCanEverTick = true;

	GetCapsuleComponent()->InitCapsuleSize(34.f, 90.f);
	bUseControllerRotationYaw = true;
	bUseControllerRotationPitch = false;
	bUseControllerRotationRoll = false;

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(GetCapsuleComponent());
	Camera->SetRelativeLocation(FVector(0.f, 0.f, 68.f)); // mat cao khoang 1,58 m
	Camera->bUsePawnControlRotation = true;
	Camera->SetFieldOfView(85.f);

	Flashlight = CreateDefaultSubobject<USpotLightComponent>(TEXT("Flashlight"));
	Flashlight->SetupAttachment(Camera);
	Flashlight->SetRelativeLocation(FVector(10.f, 18.f, -18.f));
	Flashlight->IntensityUnits = ELightUnits::Lumens;
	Flashlight->Intensity = 900.f;
	Flashlight->AttenuationRadius = 2500.f;
	Flashlight->InnerConeAngle = 12.f;
	Flashlight->OuterConeAngle = 30.f;
	Flashlight->SetLightColor(FLinearColor(1.f, 0.95f, 0.85f));
	Flashlight->SetVisibility(false);

	Grabber = CreateDefaultSubobject<UPhysicsHandleComponent>(TEXT("Grabber"));

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->MaxWalkSpeed = WalkSpeed;
	Move->JumpZVelocity = 380.f;
	Move->AirControl = 0.3f;
	Move->bOrientRotationToMovement = false;
	Move->MaxStepHeight = 45.f;
	Move->bCanWalkOffLedgesWhenCrouching = true;
}

ATokyoPlayerController* ATokyoCharacter::TokyoPC() const
{
	return Cast<ATokyoPlayerController>(GetController());
}

// ------------------------------------------------------------------ input

UInputAction* ATokyoCharacter::NewAction(EInputActionValueType Type)
{
	UInputAction* Action = NewObject<UInputAction>(this);
	Action->ValueType = Type;
	return Action;
}

void ATokyoCharacter::MapKey(UInputAction* Action, const FKey& Key, bool bNegate, bool bSwizzle)
{
	FEnhancedActionKeyMapping& Map = Mapping->MapKey(Action, Key);
	if (bSwizzle)
	{
		Map.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(this));
	}
	if (bNegate)
	{
		Map.Modifiers.Add(NewObject<UInputModifierNegate>(this));
	}
}

void ATokyoCharacter::BuildInput()
{
	if (Mapping)
	{
		return;
	}
	Mapping = NewObject<UInputMappingContext>(this);

	MoveAction = NewAction(EInputActionValueType::Axis2D);
	MapKey(MoveAction, EKeys::W, false, true);
	MapKey(MoveAction, EKeys::S, true, true);
	MapKey(MoveAction, EKeys::D);
	MapKey(MoveAction, EKeys::A, true);
	MapKey(MoveAction, EKeys::Gamepad_Left2D);

	LookAction = NewAction(EInputActionValueType::Axis2D);
	MapKey(LookAction, EKeys::Mouse2D);

	LookStickAction = NewAction(EInputActionValueType::Axis2D);
	MapKey(LookStickAction, EKeys::Gamepad_Right2D);

	JumpAction = NewAction(EInputActionValueType::Boolean);
	MapKey(JumpAction, EKeys::SpaceBar);
	MapKey(JumpAction, EKeys::Gamepad_FaceButton_Bottom);

	SprintAction = NewAction(EInputActionValueType::Boolean);
	MapKey(SprintAction, EKeys::LeftShift);
	MapKey(SprintAction, EKeys::Gamepad_LeftThumbstick);

	UseAction = NewAction(EInputActionValueType::Boolean);
	MapKey(UseAction, EKeys::E);
	MapKey(UseAction, EKeys::Enter);
	MapKey(UseAction, EKeys::Gamepad_FaceButton_Left);

	FlashAction = NewAction(EInputActionValueType::Boolean);
	MapKey(FlashAction, EKeys::F);
	MapKey(FlashAction, EKeys::Gamepad_DPad_Up);

	PhotoAction = NewAction(EInputActionValueType::Boolean);
	MapKey(PhotoAction, EKeys::P);
	MapKey(PhotoAction, EKeys::Gamepad_DPad_Down);

	GrabAction = NewAction(EInputActionValueType::Boolean);
	MapKey(GrabAction, EKeys::LeftMouseButton);
	MapKey(GrabAction, EKeys::Gamepad_RightTrigger);

	ThrowAction = NewAction(EInputActionValueType::Boolean);
	MapKey(ThrowAction, EKeys::RightMouseButton);
	MapKey(ThrowAction, EKeys::Gamepad_LeftTrigger);

	BagAction = NewAction(EInputActionValueType::Boolean);
	MapKey(BagAction, EKeys::Tab);
	MapKey(BagAction, EKeys::I);
	MapKey(BagAction, EKeys::Gamepad_FaceButton_Top);

	JournalAction = NewAction(EInputActionValueType::Boolean);
	MapKey(JournalAction, EKeys::J);
	MapKey(JournalAction, EKeys::Gamepad_Special_Left);

	HelpAction = NewAction(EInputActionValueType::Boolean);
	MapKey(HelpAction, EKeys::H);
	MapKey(HelpAction, EKeys::F1);
	MapKey(HelpAction, EKeys::Gamepad_Special_Right);

	UpAction = NewAction(EInputActionValueType::Boolean);
	MapKey(UpAction, EKeys::Up);
	MapKey(UpAction, EKeys::MouseScrollUp);
	MapKey(UpAction, EKeys::Gamepad_DPad_Left);

	DownAction = NewAction(EInputActionValueType::Boolean);
	MapKey(DownAction, EKeys::Down);
	MapKey(DownAction, EKeys::MouseScrollDown);
	MapKey(DownAction, EKeys::Gamepad_DPad_Right);

	CancelAction = NewAction(EInputActionValueType::Boolean);
	MapKey(CancelAction, EKeys::Q);
	MapKey(CancelAction, EKeys::BackSpace);
	MapKey(CancelAction, EKeys::Gamepad_FaceButton_Right);

	HourAction = NewAction(EInputActionValueType::Boolean);
	MapKey(HourAction, EKeys::T);
}

void ATokyoCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	BuildInput();

	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!Input)
	{
		UE_LOG(LogTokyo, Error, TEXT("Can EnhancedInputComponent: kiem tra Config/DefaultInput.ini"));
		return;
	}
	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ATokyoCharacter::OnMove);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &ATokyoCharacter::OnLook);
	Input->BindAction(LookStickAction, ETriggerEvent::Triggered, this, &ATokyoCharacter::OnLookStick);
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnJump);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, this, &ATokyoCharacter::OnJumpEnd);
	Input->BindAction(SprintAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnSprintStart);
	Input->BindAction(SprintAction, ETriggerEvent::Completed, this, &ATokyoCharacter::OnSprintEnd);
	Input->BindAction(UseAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnUse);
	Input->BindAction(FlashAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnFlashlight);
	Input->BindAction(PhotoAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnPhoto);
	Input->BindAction(GrabAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnGrab);
	Input->BindAction(ThrowAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnThrow);
	Input->BindAction(BagAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnBag);
	Input->BindAction(JournalAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnJournal);
	Input->BindAction(HelpAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnHelp);
	Input->BindAction(UpAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnMenuUp);
	Input->BindAction(DownAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnMenuDown);
	Input->BindAction(CancelAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnCancel);
	Input->BindAction(HourAction, ETriggerEvent::Started, this, &ATokyoCharacter::OnSkipHour);
}

void ATokyoCharacter::PawnClientRestart()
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
	GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
}

// ------------------------------------------------------------------ hanh dong

void ATokyoCharacter::OnMove(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	ATokyoPlayerController* PC = TokyoPC();
	if (PC && PC->IsModal())
	{
		if (PC->Menu.bOpen && MenuNavCooldown <= 0.f && FMath::Abs(Axis.Y) > 0.6f)
		{
			PC->MenuMove(Axis.Y > 0.f ? -1 : 1);
			MenuNavCooldown = 0.22f;
		}
		return;
	}
	if (!Controller)
	{
		return;
	}
	const FRotator Yaw(0.f, Controller->GetControlRotation().Yaw, 0.f);
	const FRotationMatrix R(Yaw);
	AddMovementInput(R.GetUnitAxis(EAxis::X), Axis.Y);
	AddMovementInput(R.GetUnitAxis(EAxis::Y), Axis.X);
}

void ATokyoCharacter::OnLook(const FInputActionValue& Value)
{
	if (!Controller)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	// Dat truc tiep goc nhin de khong phu thuoc thang do input cu (legacy input scale).
	FRotator R = Controller->GetControlRotation();
	R.Yaw += Axis.X * 2.5f * MouseSensitivity;
	R.Pitch = FMath::ClampAngle(R.Pitch + Axis.Y * 2.5f * MouseSensitivity, -85.f, 85.f);
	Controller->SetControlRotation(R);
}

void ATokyoCharacter::OnLookStick(const FInputActionValue& Value)
{
	if (!Controller)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	const float Dt = GetWorld() ? GetWorld()->GetDeltaSeconds() : 0.016f;
	FRotator R = Controller->GetControlRotation();
	R.Yaw += Axis.X * 140.f * Dt;
	R.Pitch = FMath::ClampAngle(R.Pitch + Axis.Y * 100.f * Dt, -85.f, 85.f);
	Controller->SetControlRotation(R);
}

void ATokyoCharacter::OnJump()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (PC && PC->Karaoke.bActive)
	{
		PC->KaraokeBeat();
		return;
	}
	if (PC && PC->IsModal())
	{
		return;
	}
	Jump();
}

void ATokyoCharacter::OnJumpEnd()
{
	StopJumping();
}

void ATokyoCharacter::OnSprintStart()
{
	GetCharacterMovement()->MaxWalkSpeed = RunSpeed;
}

void ATokyoCharacter::OnSprintEnd()
{
	GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
}

void ATokyoCharacter::OnUse()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (!PC)
	{
		return;
	}
	if (PC->Karaoke.bActive)
	{
		return;
	}
	if (PC->IsModal())
	{
		PC->MenuConfirm();
		return;
	}
	if (PC->Panel != ETokyoPanel::None)
	{
		PC->Panel = ETokyoPanel::None;
	}
	PC->UseFocus();
}

void ATokyoCharacter::OnFlashlight()
{
	SetFlashlight(!IsFlashlightOn());
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		PC->PlayTune(TEXT("X:0.1"), 300.f, 0.15f);
	}
}

void ATokyoCharacter::SetFlashlight(bool bOn)
{
	Flashlight->SetVisibility(bOn);
}

bool ATokyoCharacter::IsFlashlightOn() const
{
	return Flashlight->IsVisible();
}

void ATokyoCharacter::OnPhoto()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (PC && !PC->IsModal())
	{
		PC->TakePhoto();
	}
}

void ATokyoCharacter::OnGrab()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (PC && PC->IsModal())
	{
		if (!PC->Karaoke.bActive)
		{
			PC->MenuConfirm();
		}
		return;
	}
	if (IsHolding())
	{
		DropHeld();
		return;
	}
	const FVector Start = Camera->GetComponentLocation();
	const FVector End = Start + Camera->GetForwardVector() * 260.f;
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TokyoGrab), false, this);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		return;
	}
	UPrimitiveComponent* Comp = Hit.GetComponent();
	if (!Comp || !Comp->IsSimulatingPhysics() || Comp->GetMass() > MaxLiftKg)
	{
		return;
	}
	HoldDistance = FMath::Clamp(Hit.Distance, 120.f, 200.f);
	Grabber->GrabComponentAtLocationWithRotation(Comp, NAME_None, Comp->GetComponentLocation(), Comp->GetComponentRotation());
}

void ATokyoCharacter::OnThrow()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (PC && PC->IsModal())
	{
		PC->MenuCancel();
		return;
	}
	UPrimitiveComponent* Held = Grabber->GetGrabbedComponent();
	if (!Held)
	{
		return;
	}
	Grabber->ReleaseComponent();
	Held->AddImpulse(Camera->GetForwardVector() * ThrowSpeed + FVector(0.f, 0.f, 150.f), NAME_None, true);
}

bool ATokyoCharacter::IsHolding() const
{
	return Grabber && Grabber->GetGrabbedComponent() != nullptr;
}

void ATokyoCharacter::DropHeld()
{
	if (IsHolding())
	{
		Grabber->ReleaseComponent();
	}
}

void ATokyoCharacter::OnBag()
{
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		if (PC->Menu.bOpen)
		{
			PC->CloseMenu();
		}
		else
		{
			PC->OpenBag();
		}
	}
}

void ATokyoCharacter::OnJournal()
{
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		PC->TogglePanel(ETokyoPanel::Journal);
	}
}

void ATokyoCharacter::OnHelp()
{
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		PC->TogglePanel(ETokyoPanel::Help);
	}
}

void ATokyoCharacter::OnMenuUp()
{
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		PC->MenuMove(-1);
	}
}

void ATokyoCharacter::OnMenuDown()
{
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		PC->MenuMove(1);
	}
}

void ATokyoCharacter::OnCancel()
{
	if (ATokyoPlayerController* PC = TokyoPC())
	{
		PC->MenuCancel();
	}
}

void ATokyoCharacter::OnSkipHour()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (PC && !PC->IsModal())
	{
		PC->SkipHour();
	}
}

// ------------------------------------------------------------------ tick

void ATokyoCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	MenuNavCooldown = FMath::Max(0.f, MenuNavCooldown - DeltaSeconds);
	if (IsLocallyControlled())
	{
		UpdateFocus();
		UpdateHeld();
	}
}

void ATokyoCharacter::UpdateFocus()
{
	ATokyoPlayerController* PC = TokyoPC();
	if (!PC)
	{
		return;
	}
	if (PC->IsModal())
	{
		PC->SetFocus(nullptr, FTokyoUse());
		return;
	}
	const FVector Start = Camera->GetComponentLocation();
	const FVector End = Start + Camera->GetForwardVector() * ReachDistance;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TokyoFocus), false, this);
	if (UPrimitiveComponent* Held = Grabber->GetGrabbedComponent())
	{
		Params.AddIgnoredComponent(Held);
	}
	FHitResult Hit;
	AActor* Target = nullptr;
	FTokyoUse Use;
	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		if (ITokyoUsable* Usable = Cast<ITokyoUsable>(Hit.GetActor()))
		{
			if (Usable->GetUse(Hit, Use))
			{
				Target = Hit.GetActor();
			}
		}
	}
	PC->SetFocus(Target, Use);
}

void ATokyoCharacter::UpdateHeld()
{
	if (!IsHolding())
	{
		return;
	}
	const FVector Target = Camera->GetComponentLocation() + Camera->GetForwardVector() * HoldDistance;
	Grabber->SetTargetLocation(Target);
}
