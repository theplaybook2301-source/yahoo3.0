#include "TokyoDayNight.h"
#include "TokyoTrip.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "UObject/UnrealType.h"
#include "UObject/UObjectIterator.h"
#include "EngineUtils.h"

namespace
{
	TWeakObjectPtr<ATokyoDayNight> GDayNight;

	// Chu ky chung cua dong ho vat lieu: man hinh 8 s x 16 khung = 128 s, den giao thong 40 s -> BCNN 640 s.
	constexpr float ClockWrap = 640.f;

	// Ba lop mua: gan (giot to, thua), vua, xa (day, mo).
	struct FRainLayerDef
	{
		float Radius;
		float Height;
		float Density;
		float Bright;
	};
	const FRainLayerDef RainDefs[3] = {
		{ 260.f, 1200.f, 150.f, 0.55f },
		{ 650.f, 1600.f, 280.f, 0.42f },
		{ 1500.f, 2400.f, 460.f, 0.30f },
	};

	// Dat mot thuoc tinh int theo ten qua reflection. Khong gay loi bien dich neu ban engine doi ten hay bo
	// thuoc tinh; tra ve true neu gia tri vua thay doi.
	bool SetIntPropertyByName(UObject* Obj, const TCHAR* Name, int32 Value)
	{
		if (!Obj)
		{
			return false;
		}
		FIntProperty* Prop = FindFProperty<FIntProperty>(Obj->GetClass(), FName(Name));
		if (!Prop || Prop->GetPropertyValue_InContainer(Obj) == Value)
		{
			return false;
		}
		Prop->SetPropertyValue_InContainer(Obj, Value);
		return true;
	}

	// Do uu tien forward shading cua den chinh: cao hon moi DirectionalLight khac (mac dinh 0).
	constexpr int32 SunForwardShadingPriority = 10;
}

ATokyoDayNight::ATokyoDayNight()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	// Khong tao DirectionalLight thu hai cho mat trang nua: hai den dinh huong cung do uu tien la nguyen nhan
	// canh bao "Multiple directional lights are competing". Mat trang dung chinh den Sun cua level (UpdateSunLight).

	TimeCollection = TSoftObjectPtr<UMaterialParameterCollection>(
		FSoftObjectPath(TEXT("/Game/Tokyo/Materials/MPC_TokyoTime.MPC_TokyoTime")));
	RainMesh = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Tokyo/Props/RainCylinder.RainCylinder")));
	RainMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Tokyo/Materials/M_TokyoRain.M_TokyoRain")));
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

FString ATokyoDayNight::WeatherName(ETokyoWeather InWeather)
{
	switch (InWeather)
	{
	case ETokyoWeather::Cloudy: return TEXT("Nhiều mây");
	case ETokyoWeather::Rain:   return TEXT("Mưa");
	case ETokyoWeather::Storm:  return TEXT("Mưa giông");
	default:                    return TEXT("Trời quang");
	}
}

ATokyoDayNight::FWeatherLook ATokyoDayNight::LookFor(ETokyoWeather InWeather)
{
	switch (InWeather)
	{
	case ETokyoWeather::Cloudy: return { 1.35f, 0.40f, 0.12f, 0.00f, 0.15f };
	case ETokyoWeather::Rain:   return { 2.00f, 0.15f, 0.30f, 0.65f, 0.30f };
	case ETokyoWeather::Storm:  return { 2.80f, 0.07f, 0.45f, 1.00f, 0.60f };
	default:                    return { 1.00f, 1.00f, 0.00f, 0.00f, 0.00f };
	}
}

FString ATokyoDayNight::PresetName(ETokyoTimePreset InPreset)
{
	switch (InPreset)
	{
	case ETokyoTimePreset::Day:        return TEXT("Ban ngày");
	case ETokyoTimePreset::GoldenHour: return TEXT("Chiều vàng");
	case ETokyoTimePreset::BlueHour:   return TEXT("Giờ xanh (chạng vạng)");
	case ETokyoTimePreset::Night:      return TEXT("Ban đêm");
	default:                           return TEXT("Tùy chỉnh");
	}
}

ETokyoTimePreset ATokyoDayNight::GetStartPreset() const
{
	return bStartAtBlueHour ? ETokyoTimePreset::BlueHour : StartPreset;
}

void ATokyoDayNight::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	HideLegacyLights();
	UWorld* World = GetWorld();
	if (World && !World->IsGameWorld() && !IsTemplate())
	{
		// Xem truoc trong editor: dung preset gio, thoi tiet, do uot ngay lap tuc.
		const ETokyoTimePreset StartP = GetStartPreset();
		LastPreset = StartP;
		if (StartP != ETokyoTimePreset::Custom)
		{
			Hour = HourForPreset(StartP);
		}
		Wetness = FMath::Max(InitialWetness, LookFor(Weather).Rain > 0.f ? 0.85f : 0.f);
		FindSceneActors();
		UpdateWeather(0.f, true);
		UpdateSky();
	}
}

void ATokyoDayNight::BeginPlay()
{
	Super::BeginPlay();
	GDayNight = this;
	HideLegacyLights();
	Collection = TimeCollection.LoadSynchronous();
	if (!Collection)
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chua co MPC_TokyoTime (chay tokyo_import.py): cua so se khong sang ve dem."));
	}
	const ETokyoTimePreset StartP = GetStartPreset();
	LastPreset = StartP;
	if (StartP != ETokyoTimePreset::Custom)
	{
		Hour = HourForPreset(StartP);
	}
	Clock = 0.f;
	Wetness = FMath::Max(InitialWetness, LookFor(Weather).Rain > 0.f ? 0.85f : 0.f);
	FindSceneActors();
	BuildRain();
	UpdateWeather(0.f, true);
	UpdateSky();
}

void ATokyoDayNight::HideLegacyLights()
{
	// Level luu tu ban truoc co the con component MoonLight (DirectionalLight thu hai) trong actor nay.
	// An no di de chi con mot den dinh huong; khong xoa gi trong level.
	TInlineComponentArray<UDirectionalLightComponent*> Own(this);
	for (UDirectionalLightComponent* L : Own)
	{
		if (L && L->IsVisible())
		{
			L->SetVisibility(false);
			UE_LOG(LogTokyo, Log, TEXT("An den dinh huong cu %s trong TokyoDayNight (mat trang nay dung den Sun)."), *L->GetName());
		}
	}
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
		// Uu tien den dang lam "mat troi cua khi quyen"; neu khong co thi lay den dau tien.
		ADirectionalLight* First = nullptr;
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			if (!First)
			{
				First = *It;
			}
			const ULightComponent* LC = It->GetLightComponent();
			if (LC && LC->IsUsedAsAtmosphereSunLight())
			{
				Sun = *It;
				break;
			}
		}
		if (!Sun.IsValid() && First)
		{
			Sun = First;
		}
		PrepareSunLight();
	}
	if (!Fog.IsValid())
	{
		for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
		{
			Fog = *It;
			break;
		}
	}
	if (Fog.IsValid() && BaseFogDensity < 0.f)
	{
		if (const UExponentialHeightFogComponent* FC = Fog->GetComponent())
		{
			BaseFogDensity = FC->FogDensity;
			BaseFogExtinction = FC->VolumetricFogExtinctionScale;
		}
	}
	if (!Post.IsValid())
	{
		for (TActorIterator<APostProcessVolume> It(World); It; ++It)
		{
			if (It->bUnbound)
			{
				Post = *It;
				break;
			}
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

void ATokyoDayNight::PrepareSunLight()
{
	ADirectionalLight* S = Sun.Get();
	if (!S)
	{
		UE_LOG(LogTokyo, Warning, TEXT("Level chua co DirectionalLight: chay tokyo_import.py de dung lai bau troi."));
		return;
	}
	if (USceneComponent* SC = S->GetRootComponent())
	{
		if (SC->Mobility != EComponentMobility::Movable)
		{
			SC->SetMobility(EComponentMobility::Movable);
		}
	}
	UDirectionalLightComponent* DLC = Cast<UDirectionalLightComponent>(S->GetLightComponent());
	if (!DLC)
	{
		return;
	}
	// Den nay la den duy nhat cho forward shading, vat trong suot, may the tich va khi quyen.
	if (SetIntPropertyByName(DLC, TEXT("ForwardShadingPriority"), SunForwardShadingPriority))
	{
		DLC->MarkRenderStateDirty();
	}
	if (!DLC->IsUsedAsAtmosphereSunLight())
	{
		DLC->SetAtmosphereSunLight(true);
	}

	// Bao (khong xoa) cac den dinh huong khac nguoi dung tu them vao level.
	if (bWarnedExtraLights)
	{
		return;
	}
	UWorld* World = GetWorld();
	TArray<FString> Extra;
	for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
	{
		UDirectionalLightComponent* Other = *It;
		if (Other && Other != DLC && Other->GetWorld() == World && Other->IsRegistered() && Other->IsVisible() &&
			Other->GetOwner() != this)
		{
			Extra.Add(Other->GetOwner() ? Other->GetOwner()->GetName() : Other->GetName());
		}
	}
	if (Extra.Num() > 0)
	{
		bWarnedExtraLights = true;
		UE_LOG(LogTokyo, Warning,
			TEXT("Level co them %d DirectionalLight ngoai %s: %s. Den chinh da duoc uu tien (ForwardShadingPriority %d); ")
			TEXT("nen tat cac den kia de anh sang khong bi nhan doi."),
			Extra.Num(), *S->GetName(), *FString::Join(Extra, TEXT(", ")), SunForwardShadingPriority);
	}
}

void ATokyoDayNight::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	const bool bGame = World && World->IsGameWorld();
	Clock = FMath::Fmod(Clock + DeltaSeconds, ClockWrap);
	if (bGame)
	{
		AddHours(DeltaSeconds * GameMinutesPerSecond / 60.f);
	}
	UpdateWeather(DeltaSeconds, !bGame);
	if (!bGame)
	{
		UpdateSky();
	}
	UpdateRain();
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

void ATokyoDayNight::ApplyPreset(ETokyoTimePreset InPreset)
{
	LastPreset = InPreset;
	if (InPreset != ETokyoTimePreset::Custom)
	{
		Hour = HourForPreset(InPreset);
	}
	UpdateSky();
}

FString ATokyoDayNight::CyclePreset()
{
	ETokyoTimePreset Next = ETokyoTimePreset::Day;
	switch (LastPreset)
	{
	case ETokyoTimePreset::Day:        Next = ETokyoTimePreset::GoldenHour; break;
	case ETokyoTimePreset::GoldenHour: Next = ETokyoTimePreset::BlueHour; break;
	case ETokyoTimePreset::BlueHour:   Next = ETokyoTimePreset::Night; break;
	default:                           Next = ETokyoTimePreset::Day; break;
	}
	ApplyPreset(Next);
	return PresetName(Next);
}

float ATokyoDayNight::HourForPreset(ETokyoTimePreset InPreset) const
{
	switch (InPreset)
	{
	case ETokyoTimePreset::Day:        return DayHour;
	case ETokyoTimePreset::GoldenHour: return SolveAfternoonElevation(GoldenHourSunElevation);
	case ETokyoTimePreset::BlueHour:   return SolveAfternoonElevation(BlueHourSunElevation);
	case ETokyoTimePreset::Night:      return NightHour;
	default:                           return Hour;
	}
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
	UpdateRain();
	UpdateCamera();
	PushParameters();
}

// ------------------------------------------------------------------ thoi tiet

void ATokyoDayNight::SetWeather(ETokyoWeather NewWeather, bool bInstant)
{
	Weather = NewWeather;
	if (bInstant)
	{
		UpdateWeather(0.f, true);
	}
}

FString ATokyoDayNight::CycleWeather()
{
	const uint8 Next = (static_cast<uint8>(Weather) + 1) % 4;
	SetWeather(static_cast<ETokyoWeather>(Next), false);
	return WeatherName(Weather);
}

void ATokyoDayNight::UpdateWeather(float DeltaSeconds, bool bInstant)
{
	const FWeatherLook Target = LookFor(Weather);
	// Chuyen dan trong ~6 giay (may keo den, mua nang hat dan).
	const float K = bInstant ? 1.f : 1.f - FMath::Exp(-DeltaSeconds / 6.f);
	FogMul = FMath::Lerp(FogMul, Target.FogMul, K);
	SunMul = FMath::Lerp(SunMul, Target.SunMul, K);
	Overcast = FMath::Lerp(Overcast, Target.Overcast, K);
	RainNow = FMath::Lerp(RainNow, Target.Rain, K);
	WindNow = FMath::Lerp(WindNow, BaseWind + Target.Wind, K);
	if (RainNow < 0.002f)
	{
		RainNow = 0.f;
	}

	// Duong uot nhanh khi mua (~45 s), kho cham (~15 phut that).
	if (!bInstant)
	{
		if (RainNow > 0.05f)
		{
			Wetness = FMath::Min(1.f, Wetness + DeltaSeconds * RainNow / 45.f);
		}
		else
		{
			Wetness = FMath::Max(0.f, Wetness - DeltaSeconds / 900.f);
		}
	}
	else if (Target.Rain > 0.f)
	{
		Wetness = FMath::Max(Wetness, 0.85f);
	}

	Night = FMath::Max(NightSun, Overcast);

	if (AExponentialHeightFog* F = Fog.Get())
	{
		if (UExponentialHeightFogComponent* FC = F->GetComponent())
		{
			if (BaseFogDensity >= 0.f)
			{
				const float Density = BaseFogDensity * FogMul;
				if (!FMath::IsNearlyEqual(FC->FogDensity, Density, 1e-5f))
				{
					FC->SetFogDensity(Density);
				}
				const float Ext = BaseFogExtinction * (1.f + (FogMul - 1.f) * 0.6f);
				if (!FMath::IsNearlyEqual(FC->VolumetricFogExtinctionScale, Ext, 1e-3f))
				{
					FC->SetVolumetricFogExtinctionScale(Ext);
				}
			}
			// Suong ve dem hat anh den thanh pho (may thap phan chieu manh hon).
			const FLinearColor Glow = LightPollution * (NightSun * (1.f + Overcast * 2.f));
			if (!FC->FogInscatteringLuminance.Equals(Glow, 1e-4f))
			{
				FC->SetFogInscatteringColor(Glow);
			}
		}
	}
	UpdateSunLight();
	UpdateCamera();
	PushParameters();
}

void ATokyoDayNight::BuildRain()
{
	for (UStaticMeshComponent* C : RainLayers)
	{
		if (C)
		{
			C->DestroyComponent();
		}
	}
	RainLayers.Reset();
	UStaticMesh* Mesh = RainMesh.LoadSynchronous();
	UMaterialInterface* Mat = RainMaterial.LoadSynchronous();
	if (!Mesh || !Mat)
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chua co RainCylinder/M_TokyoRain (chay make_props.py + tokyo_import.py): mua se khong hien."));
		return;
	}
	const FBoxSphereBounds B = Mesh->GetBounds();
	RainBoundsOrigin = B.Origin;
	RainBoundsExtent = FVector(FMath::Max(B.BoxExtent.X, 1.f), FMath::Max(B.BoxExtent.Y, 1.f), FMath::Max(B.BoxExtent.Z, 1.f));
	for (int32 i = 0; i < 3; ++i)
	{
		const FRainLayerDef& D = RainDefs[i];
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this,
			MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), TEXT("RainLayer")), RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(Root);
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetUsingAbsoluteScale(true);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetReceivesDecals(false);
		C->SetCanEverAffectNavigation(false);
		C->bAffectDistanceFieldLighting = false;
		C->bAffectDynamicIndirectLighting = false;
		C->SetTranslucentSortPriority(10 - i);
		C->SetBoundsScale(4.f);
		if (UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Mat, this))
		{
			MID->SetScalarParameterValue(TEXT("Density"), D.Density);
			MID->SetScalarParameterValue(TEXT("Speed"), RainDropSpeed / (D.Height * 0.5f));
			MID->SetScalarParameterValue(TEXT("Layer"), static_cast<float>(i));
			MID->SetScalarParameterValue(TEXT("Bright"), D.Bright);
			C->SetMaterial(0, MID);
		}
		const float Rxy = FMath::Max(RainBoundsExtent.X, RainBoundsExtent.Y);
		C->SetWorldScale3D(FVector(D.Radius / Rxy, D.Radius / Rxy, D.Height / (2.f * RainBoundsExtent.Z)));
		C->SetVisibility(false);
		C->RegisterComponent();
		RainLayers.Add(C);
	}
}

void ATokyoDayNight::UpdateRain()
{
	if (RainLayers.Num() == 0)
	{
		return;
	}
	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	const bool bShow = RainNow > 0.01f && !bIndoor && PC && PC->PlayerCameraManager;
	for (int32 i = 0; i < RainLayers.Num(); ++i)
	{
		UStaticMeshComponent* C = RainLayers[i];
		if (!C)
		{
			continue;
		}
		if (C->IsVisible() != bShow)
		{
			C->SetVisibility(bShow);
		}
		if (!bShow)
		{
			continue;
		}
		const FRainLayerDef& D = RainDefs[i];
		const FVector Cam = PC->PlayerCameraManager->GetCameraLocation();
		const float ScaleZ = D.Height / (2.f * RainBoundsExtent.Z);
		const float Bottom = static_cast<float>(RainBoundsOrigin.Z - RainBoundsExtent.Z) * ScaleZ;
		C->SetWorldLocation(Cam - FVector(0.f, 0.f, D.Height * 0.5f + Bottom));
	}
}

// ------------------------------------------------------------------ mat troi

int32 ATokyoDayNight::DayNumber() const
{
	return DayOfYear > 0 ? DayOfYear : FDateTime::Now().GetDayOfYear();
}

void ATokyoDayNight::SunAt(float InHour, double& OutAltRad, double& OutAzRad) const
{
	const int32 N = DayNumber();
	const double Decl = FMath::DegreesToRadians(23.44 * FMath::Sin(FMath::DegreesToRadians(360.0 / 365.0 * (284.0 + N))));
	const double B = FMath::DegreesToRadians(360.0 / 365.0 * (N - 81.0));
	const double EoT = 9.87 * FMath::Sin(2.0 * B) - 7.53 * FMath::Cos(B) - 1.5 * FMath::Sin(B); // phut
	const double SolarHour = InHour + (4.0 * (Longitude - 135.0) + EoT) / 60.0;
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
	OutAltRad = Alt;
	OutAzRad = Az;
}

float ATokyoDayNight::SolveAfternoonElevation(float ElevationDeg) const
{
	// Sau buoi trua do cao mat troi giam dan: chia doi tim gio mat troi o do cao can tim.
	const double Target = FMath::DegreesToRadians(static_cast<double>(ElevationDeg));
	double Lo = 12.0;
	double Hi = 23.5;
	double Alt = 0.0;
	double Az = 0.0;
	SunAt(static_cast<float>(Lo), Alt, Az);
	if (Alt < Target)
	{
		return Hour;
	}
	SunAt(static_cast<float>(Hi), Alt, Az);
	if (Alt > Target)
	{
		return Hour;
	}
	for (int32 i = 0; i < 40; ++i)
	{
		const double Mid = 0.5 * (Lo + Hi);
		SunAt(static_cast<float>(Mid), Alt, Az);
		if (Alt > Target)
		{
			Lo = Mid;
		}
		else
		{
			Hi = Mid;
		}
	}
	return static_cast<float>(0.5 * (Lo + Hi));
}

void ATokyoDayNight::UpdateSky()
{
	SunAt(Hour, SunAltRad, SunAzRad);
	SunElevation = static_cast<float>(FMath::RadiansToDegrees(SunAltRad));
	NightSun = 1.f - FMath::SmoothStep(-6.f, 4.f, SunElevation);
	Night = FMath::Max(NightSun, Overcast);
	UpdateSunLight();
	UpdateCamera();
	PushParameters();
}

void ATokyoDayNight::UpdateSunLight()
{
	ADirectionalLight* S = Sun.Get();
	ULightComponent* LC = S ? S->GetLightComponent() : nullptr;
	if (!LC)
	{
		return;
	}
	// Mot DirectionalLight cho ca ngay lan dem. Mat troi tat dan trong 3 do tren MoonSwitchElevation, trang sang
	// dan trong 3 do duoi do; luc doi huong cuong do bang 0 nen bau troi va bong khong giat.
	const float SunFade = FMath::Clamp((SunElevation - MoonSwitchElevation) / 3.f, 0.f, 1.f);
	const float MoonFade = FMath::Clamp((MoonSwitchElevation - SunElevation) / 3.f, 0.f, 1.f);
	bMoonMode = SunElevation < MoonSwitchElevation;

	double Alt = SunAltRad;
	double Az = SunAzRad;
	float Lux = SunLux * SunMul * SunFade;
	FLinearColor Color = FLinearColor::White; // mau do/cam luc hoang hon do SkyAtmosphere tu tinh
	if (bMoonMode)
	{
		// Trang o phia doi dien mat troi. SkyAtmosphere ve no thanh dia sang nho (~2.500 nit nhu trang that).
		Az = SunAzRad + UE_DOUBLE_PI;
		Alt = FMath::DegreesToRadians(static_cast<double>(MoonElevation));
		Lux = MoonLux * MoonFade * FMath::Clamp(1.f - Overcast * 2.f, 0.f, 1.f);
		Color = MoonColor;
	}

	// Truc the gioi: X = Dong, Y = Nam, Z = len.
	const FVector ToLight(FMath::Sin(Az) * FMath::Cos(Alt), -FMath::Cos(Az) * FMath::Cos(Alt), FMath::Sin(Alt));
	S->SetActorRotation((-ToLight).Rotation());
	if (!FMath::IsNearlyEqual(LC->Intensity, Lux, FMath::Max(1e-3f, Lux * 0.002f)))
	{
		LC->SetIntensity(Lux);
	}
	if (LC->LightColor != Color.ToFColor(true))
	{
		LC->SetLightColor(Color);
	}
}

void ATokyoDayNight::UpdateCamera()
{
	APostProcessVolume* P = Post.Get();
	if (!P)
	{
		return;
	}
	// Phoi sang tu dong trong khoang hep theo gio: ngay sang ro, dem van la dem (bien hieu va man hinh noi bat).
	const float N = NightSun;
	const float MinEV = bIndoor ? IndoorMinEV100 : FMath::Lerp(DayMinEV100, NightMinEV100, N);
	const float MaxEV = FMath::Max(MinEV, bIndoor ? IndoorMaxEV100 : FMath::Lerp(DayMaxEV100, NightMaxEV100, N));
	const float Bias = bIndoor ? IndoorExposureBias : FMath::Lerp(DayExposureBias, NightExposureBias, N);
	const float Bloom = FMath::Lerp(DayBloom, NightBloom, bIndoor ? 0.5f : N);
	const float WhiteTemp = bIndoor ? DayWhiteTemp : FMath::Lerp(DayWhiteTemp, NightWhiteTemp, N);

	FPostProcessSettings& St = P->Settings;
	St.bOverride_AutoExposureMinBrightness = true;
	St.AutoExposureMinBrightness = MinEV;
	St.bOverride_AutoExposureMaxBrightness = true;
	St.AutoExposureMaxBrightness = MaxEV;
	St.bOverride_AutoExposureBias = true;
	St.AutoExposureBias = Bias;
	St.bOverride_BloomIntensity = true;
	St.BloomIntensity = Bloom;
	St.bOverride_WhiteTemp = true;
	St.WhiteTemp = WhiteTemp;
	St.bOverride_FilmGrainIntensity = true;
	St.FilmGrainIntensity = FMath::Lerp(DayGrain, NightGrain, bIndoor ? 0.4f : N);
}

void ATokyoDayNight::PushParameters()
{
	if (!Collection)
	{
		Collection = TimeCollection.LoadSynchronous();
		if (!Collection)
		{
			return;
		}
	}
	float SeasonNow = Season;
	if (SeasonNow < 0.f)
	{
		// La vang/do dam nhat khoang 1/12 (ngay ~335), nhat dan ve mua he.
		const float D = static_cast<float>(DayNumber());
		float Dist = FMath::Abs(D - 335.f);
		Dist = FMath::Min(Dist, 365.f - Dist);
		SeasonNow = FMath::Exp(-FMath::Square(Dist / 30.f));
	}
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Night"), Night);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Hour"), Hour);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Clock"), Clock);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Wetness"), Wetness);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Rain"), bIndoor ? 0.f : RainNow);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Season"), SeasonNow);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Wind"), WindNow);
}
