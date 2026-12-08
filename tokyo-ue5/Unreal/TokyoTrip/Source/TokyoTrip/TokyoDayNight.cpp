#include "TokyoDayNight.h"
#include "TokyoTrip.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Materials/MaterialParameterCollection.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "EngineUtils.h"

namespace
{
	TWeakObjectPtr<ATokyoDayNight> GDayNight;
}

ATokyoDayNight::ATokyoDayNight()
{
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	// Anh trang nhe de dem van nhin thay duong; khong lam "mat troi" cua bau troi.
	MoonLight = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("MoonLight"));
	MoonLight->SetupAttachment(Root);
	MoonLight->Intensity = 0.f;
	MoonLight->LightColor = FColor(150, 170, 255);

	TimeCollection = TSoftObjectPtr<UMaterialParameterCollection>(
		FSoftObjectPath(TEXT("/Game/Tokyo/Materials/MPC_TokyoTime.MPC_TokyoTime")));
}

ATokyoDayNight* ATokyoDayNight::Get(const UObject* WorldContext)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World)
	{
		return nullptr;
	}
	if (GDayNight.IsValid() && GDayNight->GetWorld() == World)
	{
		return GDayNight.Get();
	}
	for (TActorIterator<ATokyoDayNight> It(World); It; ++It)
	{
		GDayNight = *It;
		return *It;
	}
	return nullptr;
}

void ATokyoDayNight::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	MoonLight->SetAtmosphereSunLight(false);
}

void ATokyoDayNight::BeginPlay()
{
	Super::BeginPlay();
	GDayNight = this;
	MoonLight->SetAtmosphereSunLight(false);
	Collection = TimeCollection.LoadSynchronous();
	if (!Collection)
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chua co MPC_TokyoTime (chay tokyo_import.py): cua so se khong sang ve dem."));
	}
	FindSceneActors();
	UpdateSky();
}

void ATokyoDayNight::FindSceneActors()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!Sun.IsValid())
	{
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			Sun = *It;
			break;
		}
	}
	if (!Fog.IsValid())
	{
		for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
		{
			Fog = *It;
			break;
		}
	}
	Clouds.Reset();
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (It->GetClass()->GetName().Contains(TEXT("VolumetricCloud")))
		{
			Clouds.Add(*It);
		}
	}
}

void ATokyoDayNight::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	AddHours(DeltaSeconds * GameMinutesPerSecond / 60.f);
}

void ATokyoDayNight::SetHour(float NewHour)
{
	Hour = FMath::Fmod(FMath::Max(0.f, NewHour), 24.f);
	UpdateSky();
}

void ATokyoDayNight::AddHours(float Hours)
{
	Hour += Hours;
	while (Hour >= 24.f)
	{
		Hour -= 24.f;
		++Day;
	}
	UpdateSky();
}

FString ATokyoDayNight::GetClockText() const
{
	const int32 Minutes = FMath::FloorToInt(Hour * 60.f);
	return FString::Printf(TEXT("Ngày %d  %02d:%02d"), Day, (Minutes / 60) % 24, Minutes % 60);
}

void ATokyoDayNight::SetIndoor(bool bNewIndoor)
{
	bIndoor = bNewIndoor;
	if (AExponentialHeightFog* F = Fog.Get())
	{
		F->GetComponent()->SetVisibility(!bIndoor);
	}
	for (const TWeakObjectPtr<AActor>& C : Clouds)
	{
		if (AActor* A = C.Get())
		{
			A->SetActorHiddenInGame(bIndoor);
		}
	}
}

void ATokyoDayNight::UpdateSky()
{
	const int32 N = DayOfYear > 0 ? DayOfYear : FDateTime::Now().GetDayOfYear();
	const double Decl = FMath::DegreesToRadians(23.44 * FMath::Sin(FMath::DegreesToRadians(360.0 / 365.0 * (284.0 + N))));
	const double B = FMath::DegreesToRadians(360.0 / 365.0 * (N - 81.0));
	const double EoT = 9.87 * FMath::Sin(2.0 * B) - 7.53 * FMath::Cos(B) - 1.5 * FMath::Sin(B); // phut
	const double SolarHour = Hour + (4.0 * (Longitude - 135.0) + EoT) / 60.0;
	const double HA = FMath::DegreesToRadians(15.0 * (SolarHour - 12.0));
	const double Lat = FMath::DegreesToRadians(static_cast<double>(Latitude));

	const double SinAlt = FMath::Sin(Lat) * FMath::Sin(Decl) + FMath::Cos(Lat) * FMath::Cos(Decl) * FMath::Cos(HA);
	const double Alt = FMath::Asin(FMath::Clamp(SinAlt, -1.0, 1.0));
	const double CosAz = (FMath::Sin(Decl) - FMath::Sin(Alt) * FMath::Sin(Lat)) / FMath::Max(1e-6, FMath::Cos(Alt) * FMath::Cos(Lat));
	double Az = FMath::Acos(FMath::Clamp(CosAz, -1.0, 1.0)); // tinh tu huong Bac, theo chieu kim dong ho
	if (HA > 0.0)
	{
		Az = 2.0 * UE_DOUBLE_PI - Az;
	}
	SunElevation = static_cast<float>(FMath::RadiansToDegrees(Alt));
	Night = 1.f - FMath::SmoothStep(-6.f, 4.f, SunElevation);

	// Truc the gioi: X = Dong, Y = Nam, Z = len.
	const FVector ToSun(FMath::Sin(Az) * FMath::Cos(Alt), -FMath::Cos(Az) * FMath::Cos(Alt), FMath::Sin(Alt));
	if (ADirectionalLight* S = Sun.Get())
	{
		if (USceneComponent* SC = S->GetRootComponent())
		{
			if (SC->Mobility != EComponentMobility::Movable)
			{
				SC->SetMobility(EComponentMobility::Movable);
			}
		}
		S->SetActorRotation((-ToSun).Rotation());
	}

	// Trang o phia doi dien, cao 40 do.
	const double MoonAz = Az + UE_DOUBLE_PI;
	const double MoonAlt = FMath::DegreesToRadians(40.0);
	const FVector ToMoon(FMath::Sin(MoonAz) * FMath::Cos(MoonAlt), -FMath::Cos(MoonAz) * FMath::Cos(MoonAlt), FMath::Sin(MoonAlt));
	MoonLight->SetWorldRotation((-ToMoon).Rotation());
	MoonLight->SetIntensity(0.35f * Night);

	if (Collection && GetWorld() && GetWorld()->IsGameWorld())
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Night"), Night);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Hour"), Hour);
	}
}
