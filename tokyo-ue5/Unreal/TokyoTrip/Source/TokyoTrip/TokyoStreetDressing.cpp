#include "TokyoStreetDressing.h"
#include "TokyoTrip.h"
#include "TokyoDayNight.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/CollisionProfile.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "UObject/ConstructorHelpers.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	const FName DressingTag(TEXT("TokyoDressing"));

	// Ban kinh goc than cay (cm) theo loai: keyaki, ginkgo, phong (khop make_props.py).
	const float TrunkRadius[3] = { 24.f, 22.f, 17.f };

	// Vi tri den xe buyt trong he toa do xe (cm): X ve dau xe, Y sang phai, Z len (khop make_bus()).
	const FVector BusHead(526.f, 95.f, 68.f);
	const FVector BusTail(-526.f, 100.f, 90.f);

	TArray<TArray<double>> ReadRows(const TSharedPtr<FJsonObject>& Root, const TCHAR* Field)
	{
		TArray<TArray<double>> Out;
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Root->TryGetArrayField(Field, Arr) || !Arr)
		{
			return Out;
		}
		for (const TSharedPtr<FJsonValue>& V : *Arr)
		{
			TArray<double>& Row = Out.AddDefaulted_GetRef();
			if (V.IsValid() && V->Type == EJson::Array)
			{
				for (const TSharedPtr<FJsonValue>& N : V->AsArray())
				{
					Row.Add(N.IsValid() ? N->AsNumber() : 0.0);
				}
			}
		}
		return Out;
	}

	float Luma(const FLinearColor& C)
	{
		return 0.2126f * C.R + 0.7152f * C.G + 0.0722f * C.B;
	}
}

ATokyoStreetDressing::ATokyoStreetDressing()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	CubeShape = CubeFinder.Object;
	CylinderShape = CylFinder.Object;

	const TCHAR* PropDir = TEXT("/Game/Tokyo/Props/");
	TreeKeyaki = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(FString(PropDir) + TEXT("Tree_Keyaki.Tree_Keyaki")));
	TreeGinkgo = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(FString(PropDir) + TEXT("Tree_Ginkgo.Tree_Ginkgo")));
	TreeMaple = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(FString(PropDir) + TEXT("Tree_Maple.Tree_Maple")));
	BusMesh = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(FString(PropDir) + TEXT("Bus.Bus")));
}

void ATokyoStreetDressing::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	// Trong editor dung ngay de xem truoc; khi choi, BeginPlay dung lai (ban PIE/ban dong goi).
	UWorld* World = GetWorld();
	if (World && !World->IsGameWorld() && !IsTemplate())
	{
		Rebuild();
	}
}

void ATokyoStreetDressing::BeginPlay()
{
	Super::BeginPlay();
	Rebuild();
}

// ------------------------------------------------------------------ dung

void ATokyoStreetDressing::ClearBuilt()
{
	TInlineComponentArray<UActorComponent*> Comps(this);
	for (UActorComponent* C : Comps)
	{
		if (C && C != Root && C->ComponentHasTag(DressingTag))
		{
			C->DestroyComponent();
		}
	}
	ScreenLights.Reset();
	BusHeadLights.Reset();
	BusTailLights.Reset();
	Screens.Reset();
	Buses.Reset();
	FrameColors.Reset();
	TreeCount = 0;
}

void ATokyoStreetDressing::Rebuild()
{
	ClearBuilt();
	TArray<TArray<double>> Trees;
	if (!LoadWorld(Trees))
	{
		return;
	}
	BuildTrees(Trees);
	BuildBuses();
	BuildScreenLights();
	UpdateLights(true);
	UE_LOG(LogTokyo, Log, TEXT("Do vat pho: %d cay, %d xe buyt, %d den man hinh"), TreeCount, Buses.Num(), ScreenLights.Num());
}

bool ATokyoStreetDressing::LoadWorld(TArray<TArray<double>>& Trees)
{
	const FString Path = FPaths::ProjectContentDir() / WorldFile;
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		UE_LOG(LogTokyo, Warning, TEXT("Do vat pho: khong doc duoc %s"), *Path);
		return false;
	}
	TSharedPtr<FJsonObject> Json;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Json) || !Json.IsValid())
	{
		UE_LOG(LogTokyo, Warning, TEXT("Do vat pho: file the gioi hong %s"), *Path);
		return false;
	}

	Trees = ReadRows(Json, TEXT("trees"));

	for (const TArray<double>& R : ReadRows(Json, TEXT("buses")))
	{
		if (R.Num() >= 5)
		{
			FTokyoBusInfo& B = Buses.AddDefaulted_GetRef();
			B.Location = FVector(R[0], R[1], R[2]);
			B.Yaw = static_cast<float>(R[3]);
			B.Variant = FMath::Clamp(static_cast<int32>(R[4]), 0, 2);
		}
	}
	for (const TArray<double>& R : ReadRows(Json, TEXT("screens")))
	{
		if (R.Num() >= 7)
		{
			FTokyoScreenInfo& S = Screens.AddDefaulted_GetRef();
			S.Center = FVector(R[0], R[1], R[2]);
			S.Yaw = static_cast<float>(R[3]);
			S.Width = FMath::Max(50.f, static_cast<float>(R[4]));
			S.Height = FMath::Max(50.f, static_cast<float>(R[5]));
			S.Id = static_cast<int32>(R[6]);
		}
	}
	for (const TArray<double>& R : ReadRows(Json, TEXT("screen_frames")))
	{
		if (R.Num() >= 3)
		{
			FrameColors.Add(FLinearColor(static_cast<float>(R[0]), static_cast<float>(R[1]), static_cast<float>(R[2])));
		}
	}
	while (FrameColors.Num() < 16)
	{
		FrameColors.Add(FLinearColor(0.3f, 0.3f, 0.35f));
	}
	return true;
}

UInstancedStaticMeshComponent* ATokyoStreetDressing::MakeVisual(UStaticMesh* Mesh, const TCHAR* Name, float CullDistance, bool bWind)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this,
		MakeUniqueObjectName(this, UInstancedStaticMeshComponent::StaticClass(), FName(Name)), RF_Transient);
	C->SetMobility(EComponentMobility::Static);
	C->SetupAttachment(Root);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCullDistances(0, FMath::RoundToInt(CullDistance));
	C->SetCastShadow(true);
	if (bWind)
	{
		// Rung la (WPO) chi o gan; xa hon la dung yen, bong VSM duoc cache.
		C->WorldPositionOffsetDisableDistance = WindDistance;
	}
	// Doi xung (neu truc nhap glb can) dat o component de moi instance co dinh thuc duong.
	C->SetRelativeScale3D(FVector(1.f, MeshMirrorY < 0.f ? -1.f : 1.f, 1.f));
	C->ComponentTags.Add(DressingTag);
	C->RegisterComponent();
	return C;
}

UInstancedStaticMeshComponent* ATokyoStreetDressing::MakeBlocker(UStaticMesh* Shape, const TCHAR* Name)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this,
		MakeUniqueObjectName(this, UInstancedStaticMeshComponent::StaticClass(), FName(Name)), RF_Transient);
	C->SetMobility(EComponentMobility::Static);
	C->SetupAttachment(Root);
	C->SetStaticMesh(Shape);
	C->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	C->SetCastShadow(false);
	C->SetVisibility(false);
	C->SetHiddenInGame(true);
	C->bAffectDistanceFieldLighting = false;
	C->ComponentTags.Add(DressingTag);
	C->RegisterComponent();
	return C;
}

FTransform ATokyoStreetDressing::PropInstance(const FVector& Location, float Yaw, float Scale) const
{
	// Giong cac o ban do: dinh mesh * Scale(s, s*doixung, s) * Quay(MeshYaw), roi ty le cay, quay, dat vi tri.
	const float Mirror = MeshMirrorY < 0.f ? -1.f : 1.f;
	const FMatrix Desired =
		FScaleMatrix(FVector(MeshScale, MeshScale * Mirror, MeshScale)) *
		FRotationMatrix(FRotator(0.f, MeshYaw, 0.f)) *
		FScaleMatrix(FVector(Scale)) *
		FRotationMatrix(FRotator(0.f, Yaw, 0.f)) *
		FTranslationMatrix(Location);
	// Component da mang doi xung (1, Mirror, 1): instance = Desired * nghich dao (chinh no).
	return FTransform(Desired * FScaleMatrix(FVector(1.f, Mirror, 1.f)));
}

void ATokyoStreetDressing::BuildTrees(const TArray<TArray<double>>& Trees)
{
	UStaticMesh* Meshes[3] = { TreeKeyaki.LoadSynchronous(), TreeGinkgo.LoadSynchronous(), TreeMaple.LoadSynchronous() };
	const TCHAR* Names[3] = { TEXT("Trees_Keyaki"), TEXT("Trees_Ginkgo"), TEXT("Trees_Maple") };
	TArray<FTransform> Xf[3];
	TArray<FTransform> Trunks;
	for (const TArray<double>& R : Trees)
	{
		if (R.Num() < 6)
		{
			continue;
		}
		int32 Kind = FMath::Clamp(static_cast<int32>(R[3]), 0, 2);
		if (!Meshes[Kind])
		{
			// Thieu mot loai thi dung loai khac co san
			for (int32 k = 0; k < 3; ++k)
			{
				if (Meshes[k])
				{
					Kind = k;
					break;
				}
			}
		}
		if (!Meshes[Kind])
		{
			break;
		}
		const FVector Base(R[0], R[1], R[2]);
		const float Scale = FMath::Clamp(static_cast<float>(R[4]), 0.4f, 2.5f);
		Xf[Kind].Add(PropInstance(Base, static_cast<float>(R[5]), Scale));
		const float D = TrunkRadius[Kind] * 2.f * Scale / 100.f;
		Trunks.Add(FTransform(FRotator::ZeroRotator, Base + FVector(0.f, 0.f, 150.f), FVector(D, D, 3.f)));
	}
	for (int32 k = 0; k < 3; ++k)
	{
		if (Meshes[k] && Xf[k].Num() > 0)
		{
			UInstancedStaticMeshComponent* C = MakeVisual(Meshes[k], Names[k], TreeCullDistance, true);
			C->AddInstances(Xf[k], false, false);
			TreeCount += Xf[k].Num();
		}
	}
	if (Trunks.Num() > 0 && CylinderShape)
	{
		MakeBlocker(CylinderShape, TEXT("TreeTrunkCollision"))->AddInstances(Trunks, false, false);
	}
	if (TreeCount == 0 && Trees.Num() > 0)
	{
		UE_LOG(LogTokyo, Warning, TEXT("Do vat pho: chua co mesh cay (chay Tools/make_props.py roi tokyo_import.py)"));
	}
}

void ATokyoStreetDressing::BuildBuses()
{
	UStaticMesh* Mesh = BusMesh.LoadSynchronous();
	if (!Mesh || Buses.Num() == 0)
	{
		if (!Mesh && Buses.Num() > 0)
		{
			UE_LOG(LogTokyo, Warning, TEXT("Do vat pho: chua co mesh xe buyt Bus"));
		}
		Buses.Reset();
		return;
	}
	UInstancedStaticMeshComponent* Visual = MakeVisual(Mesh, TEXT("Buses"), BusCullDistance, false);
	Visual->SetNumCustomDataFloats(1);
	UInstancedStaticMeshComponent* Blocker = CubeShape ? MakeBlocker(CubeShape, TEXT("BusCollision")) : nullptr;
	for (const FTokyoBusInfo& B : Buses)
	{
		const int32 Index = Visual->AddInstance(PropInstance(B.Location, B.Yaw, 1.f), false);
		Visual->SetCustomDataValue(Index, 0, static_cast<float>(B.Variant), false);
		if (Blocker)
		{
			Blocker->AddInstance(FTransform(FRotator(0.f, B.Yaw, 0.f), B.Location + FVector(0.f, 0.f, 165.f),
				FVector(10.7f, 2.5f, 2.9f)), false);
		}
	}
	Visual->MarkRenderStateDirty();

	if (!bBusLights)
	{
		return;
	}
	for (int32 i = 0; i < Buses.Num(); ++i)
	{
		const FTokyoBusInfo& B = Buses[i];
		const FTransform BT(FRotator(0.f, B.Yaw, 0.f), B.Location);
		for (int32 Side = -1; Side <= 1; Side += 2)
		{
			USpotLightComponent* Head = NewObject<USpotLightComponent>(this,
				MakeUniqueObjectName(this, USpotLightComponent::StaticClass(), TEXT("BusHead")), RF_Transient);
			Head->SetMobility(EComponentMobility::Movable);
			Head->SetupAttachment(Root);
			Head->IntensityUnits = ELightUnits::Lumens;
			Head->Intensity = 0.f;
			Head->InnerConeAngle = 14.f;
			Head->OuterConeAngle = 34.f;
			Head->AttenuationRadius = 4500.f;
			Head->SourceRadius = 8.f;
			Head->SetLightColor(FLinearColor(1.f, 0.96f, 0.9f));
			Head->SetCastShadows(false);
			Head->VolumetricScatteringIntensity = 1.5f;
			Head->ComponentTags.Add(DressingTag);
			// Toa do the gioi trong file = toa do tuong doi voi actor (actor dat o goc).
			Head->SetRelativeLocationAndRotation(BT.TransformPosition(FVector(BusHead.X + 6.f, BusHead.Y * Side, BusHead.Z)),
				FRotator(-4.f, B.Yaw, 0.f));
			Head->RegisterComponent();
			BusHeadLights.Add(Head);
		}
		UPointLightComponent* Tail = NewObject<UPointLightComponent>(this,
			MakeUniqueObjectName(this, UPointLightComponent::StaticClass(), TEXT("BusTail")), RF_Transient);
		Tail->SetMobility(EComponentMobility::Movable);
		Tail->SetupAttachment(Root);
		Tail->IntensityUnits = ELightUnits::Lumens;
		Tail->Intensity = 0.f;
		Tail->AttenuationRadius = 700.f;
		Tail->SourceRadius = 15.f;
		Tail->SetLightColor(FLinearColor(1.f, 0.04f, 0.02f));
		Tail->SetCastShadows(false);
		Tail->ComponentTags.Add(DressingTag);
		Tail->SetRelativeLocation(BT.TransformPosition(FVector(BusTail.X - 25.f, 0.f, BusTail.Z)));
		Tail->RegisterComponent();
		BusTailLights.Add(Tail);
	}
}

void ATokyoStreetDressing::BuildScreenLights()
{
	if (!bScreenLights)
	{
		return;
	}
	for (const FTokyoScreenInfo& S : Screens)
	{
		URectLightComponent* L = NewObject<URectLightComponent>(this,
			MakeUniqueObjectName(this, URectLightComponent::StaticClass(), TEXT("ScreenLight")), RF_Transient);
		L->SetMobility(EComponentMobility::Movable);
		L->SetupAttachment(Root);
		L->IntensityUnits = ELightUnits::Lumens;
		L->Intensity = 0.f;
		L->SourceWidth = S.Width;
		L->SourceHeight = S.Height;
		L->BarnDoorAngle = 88.f;
		L->BarnDoorLength = 20.f;
		L->AttenuationRadius = ScreenLightRange;
		L->SetCastShadows(bScreenShadows);
		L->VolumetricScatteringIntensity = 0.8f;
		L->ComponentTags.Add(DressingTag);
		// Den nam ngay truoc mat man hinh, chieu ra ngoai (truc +X cua RectLight = huong phat sang).
		const FRotator Rot(0.f, S.Yaw, 0.f);
		L->SetRelativeLocationAndRotation(S.Center + Rot.Vector() * 40.f, Rot);
		L->RegisterComponent();
		ScreenLights.Add(L);
	}
}

// ------------------------------------------------------------------ cap nhat

int32 ATokyoStreetDressing::ScreenFrame(float Clock, int32 Id, float Period, float& OutFade)
{
	Period = FMath::Max(Period, 0.5f);
	const float Tt = Clock / Period + static_cast<float>(Id) * 0.37f;
	const float Ph = (Tt - FMath::FloorToFloat(Tt)) * Period;
	OutFade = FMath::Clamp(Ph / 0.3f, 0.f, 1.f) * FMath::Clamp((Period - Ph) / 0.3f, 0.f, 1.f);
	float Frame = FMath::FloorToFloat(Tt) * 7.f + static_cast<float>(Id) * 3.f;
	Frame = Frame - FMath::FloorToFloat(Frame / 16.f) * 16.f;
	return FMath::Clamp(FMath::FloorToInt(Frame + 0.5f), 0, 15);
}

void ATokyoStreetDressing::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UpdateLights(false);
}

void ATokyoStreetDressing::UpdateLights(bool bForce)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const ATokyoDayNight* DN = ATokyoDayNight::Get(this);
	const float Night = DN ? DN->GetNight() : 0.75f;
	const float Clock = DN ? DN->GetClock() : static_cast<float>(FMath::Fmod(World->GetTimeSeconds(), 640.0));
	const bool bIndoor = DN && DN->IsIndoor();

	// Man hinh: luminance trung binh cua khung (nit) * dien tich (m2) * pi = quang thong (lm), mau = sac do cua khung.
	const float DayK = FMath::Lerp(ScreenDayFactor, 1.f, Night);
	for (int32 i = 0; i < ScreenLights.Num() && i < Screens.Num(); ++i)
	{
		URectLightComponent* L = ScreenLights[i];
		if (!L)
		{
			continue;
		}
		const FTokyoScreenInfo& S = Screens[i];
		float Fade = 1.f;
		const int32 Frame = ScreenFrame(Clock, S.Id, ScreenPeriod, Fade);
		const FLinearColor C = FrameColors.IsValidIndex(Frame) ? FrameColors[Frame] : FLinearColor::Gray;
		const float Peak = FMath::Max3(C.R, C.G, C.B);
		const FLinearColor Chroma = Peak > 1e-4f ? FLinearColor(C.R / Peak, C.G / Peak, C.B / Peak) : FLinearColor::White;
		const float AreaM2 = S.Width * S.Height * 1e-4f;
		const float Lumens = bIndoor ? 0.f : UE_PI * AreaM2 * ScreenNits * DayK * Peak * Fade;
		if (bForce || FMath::Abs(L->Intensity - Lumens) > FMath::Max(1.f, Lumens * 0.01f))
		{
			L->SetIntensity(Lumens);
		}
		const FColor NewColor = Chroma.ToFColor(true);
		if (bForce || L->LightColor != NewColor)
		{
			L->SetLightColor(Chroma);
		}
	}

	// Xe buyt: bat den khi troi toi, tat den xa camera (choi game) cho nhe.
	LightTimer -= World->GetDeltaSeconds();
	if (!bForce && LightTimer > 0.f)
	{
		return;
	}
	LightTimer = 0.25f;
	const float BusOn = bIndoor ? 0.f : FMath::SmoothStep(0.1f, 0.5f, Night);
	FVector View = FVector::ZeroVector;
	bool bHaveView = false;
	if (World->IsGameWorld())
	{
		if (APlayerController* PC = World->GetFirstPlayerController())
		{
			if (PC->PlayerCameraManager)
			{
				View = PC->PlayerCameraManager->GetCameraLocation();
				bHaveView = true;
			}
		}
	}
	const float Range2 = FMath::Square(BusLightRange);
	for (int32 b = 0; b < Buses.Num(); ++b)
	{
		const bool bNear = !bHaveView || FVector::DistSquared(GetActorTransform().TransformPosition(Buses[b].Location), View) < Range2;
		const float K = bNear ? BusOn : 0.f;
		for (int32 s = 0; s < 2; ++s)
		{
			if (USpotLightComponent* H = BusHeadLights.IsValidIndex(b * 2 + s) ? BusHeadLights[b * 2 + s].Get() : nullptr)
			{
				H->SetVisibility(K > 0.01f);
				H->SetIntensity(BusHeadLumens * K);
			}
		}
		if (UPointLightComponent* T = BusTailLights.IsValidIndex(b) ? BusTailLights[b].Get() : nullptr)
		{
			T->SetVisibility(K > 0.01f);
			T->SetIntensity(BusTailLumens * K);
		}
	}
}
