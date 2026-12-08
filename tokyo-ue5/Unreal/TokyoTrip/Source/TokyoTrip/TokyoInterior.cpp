#include "TokyoInterior.h"
#include "TokyoTrip.h"
#include "TokyoCity.h"
#include "TokyoDayNight.h"
#include "TokyoPlayerController.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/TextRenderComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Engine/StaticMesh.h"
#include "Engine/CollisionProfile.h"
#include "UObject/ConstructorHelpers.h"

// Toa do trong phong (cm): X = 0 la tuong co cua ra pho, X = L la tuong trong cung;
// Y tu -W/2 (ben trai khi buoc vao) den W/2; Z = 0 la mat san. Actor quay mat vao trong nha.

namespace
{
	FLinearColor S(uint8 R, uint8 G, uint8 B)
	{
		return FLinearColor::FromSRGBColor(FColor(R, G, B));
	}

	const FLinearColor Black = FLinearColor::Black;

	const FLinearColor GoodsPalette[] = {
		S(214, 48, 49), S(9, 132, 227), S(253, 203, 110), S(0, 184, 148), S(232, 67, 147), S(255, 118, 117),
		S(108, 92, 231), S(250, 177, 160), S(85, 239, 196), S(245, 246, 250), S(45, 52, 54), S(225, 112, 85),
		S(129, 236, 236), S(162, 155, 254), S(255, 234, 167), S(178, 190, 195)
	};
	constexpr int32 NumGoodsColors = UE_ARRAY_COUNT(GoodsPalette);
}

ATokyoInterior::ATokyoInterior()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));
	CubeMesh = CubeFinder.Object;
	CylinderMesh = CylFinder.Object;
	SphereMesh = SphereFinder.Object;
	ConeMesh = ConeFinder.Object;
}

// ---------------------------------------------------------------------------------------------
// Dung phong
// ---------------------------------------------------------------------------------------------

void ATokyoInterior::Build(const FTokyoDoor& InDoor, int32 InFloor)
{
	Door = InDoor;
	Floor = FMath::Max(1, InFloor);
	FRandomStream R(Door.Seed * 31 + Floor);

	if (const ATokyoDayNight* DN = ATokyoDayNight::Get(this))
	{
		Night = DN->GetNight();
	}

	bStreetDoor = Floor == 1;
	if (Floor == 1)
	{
		Place = Door.Place;
	}
	else
	{
		Place = Door.Floors >= 5 ? ETokyoPlace::Office : ETokyoPlace::Home;
	}
	const bool bHasElevator = Door.Floors > 1 && Place != ETokyoPlace::Shrine;

	RoomName = TokyoData::PlaceName(Place, Floor == 1 ? Door.Sub : 0);
	if (Floor > 1)
	{
		RoomName += FString::Printf(TEXT(" - tầng %d"), Floor);
	}

	switch (Place)
	{
	case ETokyoPlace::Konbini:    L = 1400.f; W = 1000.f; H = 320.f; break;
	case ETokyoPlace::Restaurant: L = 1100.f; W = Door.Sub == 1 ? 640.f : 820.f; H = 300.f; break;
	case ETokyoPlace::Cafe:       L = 1000.f; W = 820.f; H = 310.f; break;
	case ETokyoPlace::Izakaya:    L = 1100.f; W = 820.f; H = 280.f; break;
	case ETokyoPlace::Karaoke:    L = 720.f;  W = 600.f; H = 270.f; break;
	case ETokyoPlace::Shop:       L = 1200.f; W = 900.f; H = 320.f; break;
	case ETokyoPlace::Bank:       L = 1100.f; W = 900.f; H = 330.f; break;
	case ETokyoPlace::Shrine:     L = 2600.f; W = 1700.f; H = 1400.f; break;
	case ETokyoPlace::Station:    L = 1700.f; W = 1200.f; H = 460.f; break;
	case ETokyoPlace::Office:     L = Floor == 1 ? 1200.f : 1400.f; W = 1000.f; H = Floor == 1 ? 420.f : 300.f; break;
	default:                      L = 900.f;  W = 700.f; H = 260.f; break;
	}

	ElevatorY = -(W * 0.5f - 95.f);
	EntryYaw = 0.f;
	// Cao hon mat san mot chut (nha o co san tatami cao 15 cm), nhan vat roi nhe xuong.
	EntryLocal = bStreetDoor ? FVector(150.f, 0.f, 125.f) : FVector(150.f, ElevatorY, 125.f);

	switch (Place)
	{
	case ETokyoPlace::Konbini:    BuildKonbini(R); break;
	case ETokyoPlace::Restaurant: BuildRestaurant(R); break;
	case ETokyoPlace::Cafe:       BuildCafe(R); break;
	case ETokyoPlace::Izakaya:    BuildIzakaya(R); break;
	case ETokyoPlace::Karaoke:    BuildKaraoke(R); break;
	case ETokyoPlace::Shop:       BuildShop(R); break;
	case ETokyoPlace::Bank:       BuildBank(R); break;
	case ETokyoPlace::Shrine:     BuildShrine(R); break;
	case ETokyoPlace::Station:    BuildStation(R); break;
	case ETokyoPlace::Office:     BuildOffice(R, Floor == 1); break;
	default:                      BuildHome(R); break;
	}

	if (bHasElevator)
	{
		Elevator();
	}

	if (bStreetDoor)
	{
		// Cua kinh nhin ra pho: sang luc ngay, toi luc dem.
		const FLinearColor Outside = FMath::Lerp(S(205, 220, 235), S(18, 24, 44), Night);
		const FLinearColor OutGlow = FMath::Lerp(FLinearColor(1.4f, 1.45f, 1.5f), FLinearColor(0.04f, 0.06f, 0.14f), Night);
		UStaticMeshComponent* Exit = Box(FVector(3.f, 0.f, 110.f), FVector(6.f, 120.f, 220.f), Outside, 0.1f, 0.f, OutGlow);
		Deco(FVector(5.f, -63.f, 112.f), FVector(8.f, 6.f, 226.f), S(60, 62, 66));
		Deco(FVector(5.f, 63.f, 112.f), FVector(8.f, 6.f, 226.f), S(60, 62, 66));
		Deco(FVector(5.f, 0.f, 224.f), FVector(8.f, 132.f, 6.f), S(60, 62, 66));
		Deco(FVector(7.f, 0.f, 110.f), FVector(2.f, 4.f, 218.f), S(60, 62, 66));
		Deco(FVector(80.f, 0.f, 1.f), FVector(90.f, 140.f, 2.f), S(70, 70, 72), Black, 0.95f);
		Label(FVector(8.f, 0.f, 250.f), 0.f, TEXT("EXIT"), 18.f, FColor(70, 230, 120));
		Use(Exit, ETokyoUseKind::ExitDoor, 0, TEXT("Ra phố"));
	}
}

FTransform ATokyoInterior::GetEntryTransform() const
{
	const FVector Loc = GetActorTransform().TransformPosition(EntryLocal);
	return FTransform(FRotator(0.f, GetActorRotation().Yaw + EntryYaw, 0.f), Loc);
}

bool ATokyoInterior::GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const
{
	const UPrimitiveComponent* Comp = Hit.GetComponent();
	if (!Comp)
	{
		return false;
	}
	for (int32 i = 0; i < Uses.Num(); ++i)
	{
		if (Uses[i].Comp.Get() == Comp)
		{
			OutUse.Kind = Uses[i].Kind;
			OutUse.Index = i;
			OutUse.Param = Uses[i].Param;
			OutUse.Prompt = Uses[i].Prompt;
			return true;
		}
	}
	return false;
}

void ATokyoInterior::DoUse(ATokyoPlayerController* PC, const FTokyoUse& U)
{
	if (!PC)
	{
		return;
	}
	// Chu y: ExitBuilding/thang may se huy actor nay, nen khong dung bien thanh vien sau cac lenh do.
	switch (U.Kind)
	{
	case ETokyoUseKind::ExitDoor: PC->ExitBuilding(); return;
	case ETokyoUseKind::Elevator: PC->OpenElevator(); return;
	case ETokyoUseKind::Shop:     PC->OpenShop(U.Param); return;
	case ETokyoUseKind::Vending:  PC->OpenShop(TokyoMenu::Vending); return;
	case ETokyoUseKind::PostBox:  PC->PostCard(); return;
	case ETokyoUseKind::Omikuji:  PC->DrawOmikuji(); return;
	case ETokyoUseKind::Offering: PC->Pray(); return;
	case ETokyoUseKind::Purify:   PC->Purify(); return;
	case ETokyoUseKind::Karaoke:  PC->StartKaraoke(); return;
	case ETokyoUseKind::ATM:      PC->UseATM(); return;
	case ETokyoUseKind::Ticket:   PC->UseTicketMachine(); return;
	case ETokyoUseKind::Gate:     PC->TapGate(); return;
	case ETokyoUseKind::Bed:      PC->Rest(); return;
	case ETokyoUseKind::Look:
		if (Uses.IsValidIndex(U.Index))
		{
			const FUsePoint& P = Uses[U.Index];
			PC->Toast(P.Detail.IsEmpty() ? P.Prompt : P.Detail, FLinearColor(0.6f, 0.85f, 1.f));
		}
		return;
	default:
		return;
	}
}

// ---------------------------------------------------------------------------------------------
// Cong cu dung hinh
// ---------------------------------------------------------------------------------------------

UMaterialInterface* ATokyoInterior::Mat(const FLinearColor& Color, float Rough, float Metal, const FLinearColor& Glow)
{
	if (UMaterialInterface* Shared = ATokyoCity::GetPaint(this, Color, Rough, Metal, Glow, 0.f))
	{
		return Shared;
	}
	// Khong co ATokyoCity (vi du dang thu trong mot level trong): tu tao vat lieu.
	if (!LocalBase)
	{
		LocalBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Tokyo/Materials/M_TokyoPaint.M_TokyoPaint"));
		if (!LocalBase)
		{
			LocalBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
		}
	}
	UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(LocalBase, this);
	if (!MID)
	{
		return LocalBase;
	}
	MID->SetVectorParameterValue(TEXT("Color"), Color);
	MID->SetScalarParameterValue(TEXT("Roughness"), Rough);
	MID->SetScalarParameterValue(TEXT("Metallic"), Metal);
	MID->SetVectorParameterValue(TEXT("Glow"), Glow);
	MID->SetScalarParameterValue(TEXT("GlowAtNight"), 0.f);
	LocalMats.Add(MID);
	return MID;
}

UStaticMeshComponent* ATokyoInterior::Part(UStaticMesh* Mesh, const FVector& Center, const FVector& Size,
	const FLinearColor& Color, float Rough, float Metal, const FLinearColor& Glow, float Yaw)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetupAttachment(Root);
	C->SetStaticMesh(Mesh);
	C->SetRelativeLocation(Center);
	C->SetRelativeRotation(FRotator(0.f, Yaw, 0.f));
	C->SetRelativeScale3D(Size / 100.f);
	C->SetMaterial(0, Mat(Color, Rough, Metal, Glow));
	C->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	C->SetCanEverAffectNavigation(false);
	C->RegisterComponent();
	return C;
}

UStaticMeshComponent* ATokyoInterior::Box(const FVector& Center, const FVector& Size, const FLinearColor& Color,
	float Rough, float Metal, const FLinearColor& Glow, float Yaw)
{
	return Part(CubeMesh, Center, Size, Color, Rough, Metal, Glow, Yaw);
}

UStaticMeshComponent* ATokyoInterior::Deco(const FVector& Center, const FVector& Size, const FLinearColor& Color,
	const FLinearColor& Glow, float Rough)
{
	UStaticMeshComponent* C = Part(CubeMesh, Center, Size, Color, Rough, 0.f, Glow);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	return C;
}

UStaticMeshComponent* ATokyoInterior::Cyl(const FVector& Center, float Diameter, float Height, const FLinearColor& Color,
	float Rough, float Metal, const FLinearColor& Glow)
{
	return Part(CylinderMesh, Center, FVector(Diameter, Diameter, Height), Color, Rough, Metal, Glow);
}

UStaticMeshComponent* ATokyoInterior::Ball(const FVector& Center, const FVector& Size, const FLinearColor& Color,
	const FLinearColor& Glow, float Rough)
{
	UStaticMeshComponent* C = Part(SphereMesh, Center, Size, Color, Rough, 0.f, Glow);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	return C;
}

UStaticMeshComponent* ATokyoInterior::Prop(UStaticMesh* Mesh, const FVector& Center, const FVector& Size,
	const FLinearColor& Color, float MassKg)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetupAttachment(Root);
	C->SetStaticMesh(Mesh);
	C->SetRelativeLocation(Center);
	C->SetRelativeScale3D(Size / 100.f);
	C->SetMaterial(0, Mat(Color, 0.6f, 0.f, Black));
	C->SetCollisionProfileName(UCollisionProfile::PhysicsActor_ProfileName);
	C->SetCanEverAffectNavigation(false);
	C->RegisterComponent();
	C->SetSimulatePhysics(true);
	C->SetMassOverrideInKg(NAME_None, MassKg, true);
	C->SetLinearDamping(0.15f);
	C->SetAngularDamping(0.35f);
	return C;
}

namespace
{
	/** Gan mot mieng trang tri (khong va cham) vao mot vat co vat ly; Offset/Size tinh bang cm that. */
	UStaticMeshComponent* AttachBit(AActor* Owner, UPrimitiveComponent* Parent, UStaticMesh* Mesh, const FVector& Offset,
		const FVector& Size, UMaterialInterface* Material)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(Parent);
		C->SetStaticMesh(Mesh);
		C->SetUsingAbsoluteScale(true);
		const FVector ParentScale = Parent->GetRelativeScale3D();
		C->SetRelativeLocation(Offset / ParentScale.ComponentMax(FVector(0.001f)));
		C->SetRelativeScale3D(Size / 100.f);
		C->SetMaterial(0, Material);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->RegisterComponent();
		return C;
	}
}

UStaticMeshComponent* ATokyoInterior::Chair(const FVector& Pos, float Yaw, const FLinearColor& Color, bool bBack)
{
	// Than vat ly la mot hop an (bao tron ca ghe), phan nhin thay gan vao no.
	UStaticMeshComponent* Body = Prop(CubeMesh, Pos + FVector(0.f, 0.f, 24.f), FVector(44.f, 44.f, 46.f), Color, 5.f);
	Body->SetRelativeRotation(FRotator(0.f, Yaw, 0.f));
	Body->SetHiddenInGame(true);
	Body->SetCastShadow(false);
	UMaterialInterface* Seat = Mat(Color, 0.55f, 0.f, Black);
	UMaterialInterface* Leg = Mat(S(60, 60, 62), 0.4f, 0.6f, Black);
	AttachBit(this, Body, CubeMesh, FVector(0.f, 0.f, 20.f), FVector(44.f, 44.f, 5.f), Seat);
	for (int32 i = 0; i < 4; ++i)
	{
		const float X = (i & 1) ? 18.f : -18.f;
		const float Y = (i & 2) ? 18.f : -18.f;
		AttachBit(this, Body, CubeMesh, FVector(X, Y, -3.f), FVector(4.f, 4.f, 44.f), Leg);
	}
	if (bBack)
	{
		AttachBit(this, Body, CubeMesh, FVector(-20.f, 0.f, 44.f), FVector(4.f, 42.f, 44.f), Seat);
	}
	return Body;
}

UStaticMeshComponent* ATokyoInterior::Stool(const FVector& Pos, const FLinearColor& Color, float Height)
{
	UStaticMeshComponent* Body = Prop(CubeMesh, Pos + FVector(0.f, 0.f, Height * 0.5f + 0.5f), FVector(36.f, 36.f, Height), Color, 4.f);
	Body->SetHiddenInGame(true);
	Body->SetCastShadow(false);
	UMaterialInterface* Seat = Mat(Color, 0.5f, 0.f, Black);
	UMaterialInterface* Metal = Mat(S(150, 150, 155), 0.3f, 1.f, Black);
	AttachBit(this, Body, CylinderMesh, FVector(0.f, 0.f, Height * 0.5f - 3.f), FVector(36.f, 36.f, 6.f), Seat);
	AttachBit(this, Body, CylinderMesh, FVector(0.f, 0.f, 0.f), FVector(6.f, 6.f, Height - 6.f), Metal);
	AttachBit(this, Body, CylinderMesh, FVector(0.f, 0.f, -Height * 0.5f + 1.5f), FVector(34.f, 34.f, 3.f), Metal);
	return Body;
}

void ATokyoInterior::Goods(const FVector& Center, const FVector& Size, int32 Palette)
{
	const int32 Idx = ((Palette % NumGoodsColors) + NumGoodsColors) % NumGoodsColors;
	if (GoodsISM.Num() < NumGoodsColors)
	{
		GoodsISM.SetNum(NumGoodsColors);
	}
	UInstancedStaticMeshComponent* ISM = GoodsISM[Idx];
	if (!ISM)
	{
		ISM = NewObject<UInstancedStaticMeshComponent>(this);
		ISM->SetMobility(EComponentMobility::Movable);
		ISM->SetupAttachment(Root);
		ISM->SetStaticMesh(CubeMesh);
		ISM->SetMaterial(0, Mat(GoodsPalette[Idx], 0.45f, 0.f, Black));
		ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		ISM->SetCastShadow(false);
		ISM->SetCanEverAffectNavigation(false);
		ISM->RegisterComponent();
		GoodsISM[Idx] = ISM;
	}
	ISM->AddInstance(FTransform(FRotator::ZeroRotator, Center, Size / 100.f), false);
}

void ATokyoInterior::Label(const FVector& Pos, float Yaw, const FString& Text, float Size, const FColor& Color)
{
	UTextRenderComponent* T = NewObject<UTextRenderComponent>(this);
	T->SetMobility(EComponentMobility::Movable);
	T->SetupAttachment(Root);
	T->SetRelativeLocation(Pos);
	T->SetRelativeRotation(FRotator(0.f, Yaw, 0.f));
	T->SetHorizontalAlignment(EHTA_Center);
	T->SetVerticalAlignment(EVRTA_TextCenter);
	T->SetWorldSize(Size);
	T->SetTextRenderColor(Color);
	T->SetText(FText::FromString(Text));
	T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	T->RegisterComponent();
}

FLinearColor ATokyoInterior::SkyGlow(float Strength) const
{
	return FMath::Lerp(FLinearColor(0.75f, 0.86f, 1.f), FLinearColor(0.015f, 0.025f, 0.07f), Night) * Strength;
}

void ATokyoInterior::Lamp(const FVector& Pos, const FLinearColor& Color, float Lumens, float Radius, bool bShadows)
{
	UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
	Light->SetMobility(EComponentMobility::Movable);
	Light->SetupAttachment(Root);
	Light->SetRelativeLocation(Pos);
	Light->IntensityUnits = ELightUnits::Lumens;
	Light->Intensity = Lumens;
	Light->AttenuationRadius = Radius;
	Light->SourceRadius = 8.f;
	Light->CastShadows = bShadows;
	Light->SetLightColor(Color);
	Light->RegisterComponent();
}

void ATokyoInterior::Use(UPrimitiveComponent* Comp, ETokyoUseKind Kind, int32 Param, const FString& Prompt, const FString& Detail)
{
	if (!Comp)
	{
		return;
	}
	FUsePoint P;
	P.Comp = Comp;
	P.Kind = Kind;
	P.Param = Param;
	P.Prompt = Prompt;
	P.Detail = Detail;
	Uses.Add(P);
}

void ATokyoInterior::Shell(const FLinearColor& FloorCol, const FLinearColor& WallCol, const FLinearColor& CeilCol, bool bCeiling)
{
	const float T = 20.f;
	Box(FVector(L * 0.5f, 0.f, -T * 0.5f), FVector(L + 2.f * T, W + 2.f * T, T), FloorCol, 0.55f);
	Box(FVector(-T * 0.5f, 0.f, H * 0.5f), FVector(T, W + 2.f * T, H), WallCol, 0.85f);
	Box(FVector(L + T * 0.5f, 0.f, H * 0.5f), FVector(T, W + 2.f * T, H), WallCol, 0.85f);
	Box(FVector(L * 0.5f, -W * 0.5f - T * 0.5f, H * 0.5f), FVector(L, T, H), WallCol, 0.85f);
	Box(FVector(L * 0.5f, W * 0.5f + T * 0.5f, H * 0.5f), FVector(L, T, H), WallCol, 0.85f);
	if (bCeiling)
	{
		Box(FVector(L * 0.5f, 0.f, H + T * 0.5f), FVector(L + 2.f * T, W + 2.f * T, T), CeilCol, 0.9f);
	}
	// Chan tuong
	const FLinearColor Skirt = WallCol * 0.45f;
	Deco(FVector(L * 0.5f, -W * 0.5f + 1.f, 5.f), FVector(L, 2.f, 10.f), Skirt);
	Deco(FVector(L * 0.5f, W * 0.5f - 1.f, 5.f), FVector(L, 2.f, 10.f), Skirt);
	Deco(FVector(L - 1.f, 0.f, 5.f), FVector(2.f, W, 10.f), Skirt);
}

void ATokyoInterior::Elevator()
{
	const float Y = ElevatorY;
	const FLinearColor Steel = S(176, 178, 182);
	Deco(FVector(3.f, Y, 117.f), FVector(6.f, 132.f, 234.f), S(58, 58, 62), Black, 0.4f);
	UStaticMeshComponent* DoorA = Box(FVector(8.f, Y - 26.f, 107.f), FVector(4.f, 51.f, 212.f), Steel, 0.25f, 1.f);
	UStaticMeshComponent* DoorB = Box(FVector(8.f, Y + 26.f, 107.f), FVector(4.f, 51.f, 212.f), Steel, 0.25f, 1.f);
	UStaticMeshComponent* Panel = Box(FVector(5.f, Y + 85.f, 120.f), FVector(4.f, 14.f, 28.f), S(40, 40, 44), 0.4f, 0.6f);
	Ball(FVector(8.f, Y + 85.f, 126.f), FVector(3.f, 6.f, 6.f), FLinearColor::White, FLinearColor(3.f, 1.6f, 0.4f));
	Ball(FVector(8.f, Y + 85.f, 114.f), FVector(3.f, 6.f, 6.f), FLinearColor::White, FLinearColor(0.4f, 0.4f, 0.4f));
	Deco(FVector(5.f, Y, 246.f), FVector(4.f, 50.f, 22.f), S(20, 20, 22));
	Label(FVector(8.f, Y, 246.f), 0.f, FString::Printf(TEXT("%dF"), Floor), 16.f, FColor(255, 170, 60));
	Use(DoorA, ETokyoUseKind::Elevator, 0, TEXT("Thang máy"));
	Use(DoorB, ETokyoUseKind::Elevator, 0, TEXT("Thang máy"));
	Use(Panel, ETokyoUseKind::Elevator, 0, TEXT("Thang máy"));
}

void ATokyoInterior::Window(float X, bool bLeftWall, float Width, float Bottom, float Height)
{
	const float Side = bLeftWall ? -1.f : 1.f;
	const float Y = Side * (W * 0.5f - 2.f);
	const FLinearColor Frame = S(70, 72, 76);
	Deco(FVector(X, Y, Bottom + Height * 0.5f), FVector(Width, 3.f, Height), SkyGlow(0.9f), SkyGlow(2.2f), 0.1f);
	Deco(FVector(X, Y - Side * 2.f, Bottom - 3.f), FVector(Width + 12.f, 8.f, 6.f), Frame);
	Deco(FVector(X, Y - Side * 2.f, Bottom + Height + 3.f), FVector(Width + 12.f, 8.f, 6.f), Frame);
	Deco(FVector(X - Width * 0.5f - 3.f, Y - Side * 2.f, Bottom + Height * 0.5f), FVector(6.f, 8.f, Height), Frame);
	Deco(FVector(X + Width * 0.5f + 3.f, Y - Side * 2.f, Bottom + Height * 0.5f), FVector(6.f, 8.f, Height), Frame);
	Deco(FVector(X, Y - Side * 2.f, Bottom + Height * 0.5f), FVector(4.f, 6.f, Height), Frame);
	if (Night > 0.5f)
	{
		// Den cac toa nha phia xa
		FRandomStream R(Door.Seed + static_cast<int32>(X));
		for (int32 i = 0; i < 14; ++i)
		{
			const FVector P(X + R.FRandRange(-0.45f, 0.45f) * Width, Y - Side * 2.5f,
				Bottom + R.FRandRange(0.05f, 0.7f) * Height);
			Deco(P, FVector(R.FRandRange(4.f, 9.f), 1.f, R.FRandRange(3.f, 6.f)), FLinearColor::White,
				FLinearColor(2.5f, 1.9f, 1.1f) * R.FRandRange(0.6f, 1.4f));
		}
	}
}

UStaticMeshComponent* ATokyoInterior::ShelfRow(FRandomStream& R, float X0, float X1, float Y, float Height, int32 Facing)
{
	// Facing = 0: ke hai mat dung giua phong; +1/-1: ke dua lung vao tuong, hang quay ve +Y/-Y.
	const float Len = X1 - X0;
	const float CX = (X0 + X1) * 0.5f;
	const FLinearColor Metal = S(205, 207, 210);
	Deco(FVector(CX, Y, Height * 0.5f), FVector(Len, 5.f, Height), Metal);
	TArray<float> Sides;
	if (Facing == 0)
	{
		Sides = { -1.f, 1.f };
	}
	else
	{
		Sides = { static_cast<float>(FMath::Sign(Facing)) };
	}
	const int32 Levels = FMath::Max(2, FMath::FloorToInt((Height - 20.f) / 38.f));
	const float Gap = (Height - 20.f) / Levels;
	for (float Side : Sides)
	{
		Deco(FVector(CX, Y + Side * 23.f, 6.f), FVector(Len, 42.f, 12.f), S(60, 62, 66));
		for (int32 Lv = 0; Lv < Levels; ++Lv)
		{
			const float Z = 12.f + Lv * Gap;
			Deco(FVector(CX, Y + Side * 23.f, Z), FVector(Len, 42.f, 2.5f), Metal, Black, 0.35f);
			float X = X0 + 4.f;
			const int32 Base = R.RandRange(0, NumGoodsColors - 1);
			while (X < X1 - 14.f)
			{
				const float Wd = FMath::Min(R.FRandRange(10.f, 28.f), X1 - 4.f - X);
				const float Ht = R.FRandRange(0.4f, 0.85f) * (Gap - 6.f);
				const int32 Count = R.RandRange(1, 3);
				const int32 Pal = Base + R.RandRange(0, 4);
				for (int32 k = 0; k < Count && X < X1 - 14.f; ++k)
				{
					Goods(FVector(X + Wd * 0.5f, Y + Side * 25.f, Z + 1.25f + Ht * 0.5f), FVector(Wd - 1.5f, 30.f, Ht), Pal);
					X += Wd;
				}
				X += R.FRandRange(0.f, 6.f);
			}
		}
	}
	// Hop va cham an bao ca ke: nhin vao dau tren ke cung bam E duoc.
	const float HitDepth = Facing == 0 ? 92.f : 50.f;
	const float HitY = Facing == 0 ? Y : Y + Sides[0] * 23.f;
	UStaticMeshComponent* Hit = Box(FVector(CX, HitY, Height * 0.5f), FVector(Len, HitDepth, Height), Metal);
	Hit->SetHiddenInGame(true);
	Hit->SetCastShadow(false);
	return Hit;
}

void ATokyoInterior::TableWithChairs(FRandomStream& R, const FVector& Pos, bool bRound, const FLinearColor& Wood, int32 Chairs)
{
	const float TH = 74.f;
	const FLinearColor ChairCol = Wood * R.FRandRange(0.7f, 1.1f);
	if (bRound)
	{
		Cyl(FVector(Pos.X, Pos.Y, TH - 2.f), 84.f, 4.f, Wood, 0.45f);
		Cyl(FVector(Pos.X, Pos.Y, (TH - 4.f) * 0.5f), 8.f, TH - 4.f, S(50, 50, 52), 0.4f, 0.8f);
		Cyl(FVector(Pos.X, Pos.Y, 1.5f), 46.f, 3.f, S(50, 50, 52), 0.4f, 0.8f);
		for (int32 i = 0; i < Chairs; ++i)
		{
			const float A = 360.f * i / FMath::Max(1, Chairs) + 45.f;
			const FVector Dir = FRotator(0.f, A, 0.f).Vector();
			Chair(Pos + Dir * 72.f, A, ChairCol);
		}
	}
	else
	{
		Box(FVector(Pos.X, Pos.Y, TH - 2.f), FVector(120.f, 76.f, 4.f), Wood, 0.45f);
		for (int32 i = 0; i < 4; ++i)
		{
			const float X = (i & 1) ? 54.f : -54.f;
			const float Y = (i & 2) ? 32.f : -32.f;
			Deco(FVector(Pos.X + X, Pos.Y + Y, (TH - 4.f) * 0.5f), FVector(5.f, 5.f, TH - 4.f), Wood * 0.7f);
		}
		for (int32 i = 0; i < Chairs; ++i)
		{
			const float Side = (i % 2 == 0) ? -1.f : 1.f;
			const float X = (Chairs <= 2) ? 0.f : ((i / 2) % 2 == 0 ? -30.f : 30.f);
			// Ghe quay mat vao ban: lung ghe o phia ngoai.
			Chair(FVector(Pos.X + X, Pos.Y + Side * 66.f, 0.f), Side > 0 ? -90.f : 90.f, ChairCol);
		}
	}
	// Mot vai thu tren ban
	if (R.FRand() < 0.7f)
	{
		Cyl(FVector(Pos.X + R.FRandRange(-15.f, 15.f), Pos.Y, TH + 6.f), 7.f, 12.f, S(240, 240, 240), 0.2f);
	}
}

// ---------------------------------------------------------------------------------------------
// 11 kieu phong
// ---------------------------------------------------------------------------------------------

void ATokyoInterior::BuildKonbini(FRandomStream& R)
{
	const FLinearColor Band = (Door.Seed % 3 == 0) ? S(20, 110, 200) : (Door.Seed % 3 == 1) ? S(0, 150, 90) : S(230, 90, 30);
	Shell(S(222, 222, 216), S(238, 238, 234), S(245, 245, 242));
	Deco(FVector(L * 0.5f, W * 0.5f - 1.5f, 230.f), FVector(L, 3.f, 14.f), Band, Band * 0.5f);
	Deco(FVector(L * 0.5f, -W * 0.5f + 1.5f, 230.f), FVector(L, 3.f, 14.f), Band, Band * 0.5f);

	// Den tran
	for (int32 i = 0; i < 5; ++i)
	{
		const float X = 200.f + i * (L - 350.f) / 4.f;
		Deco(FVector(X, -220.f, H - 3.f), FVector(200.f, 26.f, 4.f), FLinearColor::White, FLinearColor(6.f, 6.f, 6.f));
		Deco(FVector(X, 220.f, H - 3.f), FVector(200.f, 26.f, 4.f), FLinearColor::White, FLinearColor(6.f, 6.f, 6.f));
	}
	Lamp(FVector(L * 0.3f, 0.f, H - 40.f), FLinearColor(1.f, 0.98f, 0.95f), 6000.f, 1400.f, true);
	Lamp(FVector(L * 0.75f, 0.f, H - 40.f), FLinearColor(1.f, 0.98f, 0.95f), 6000.f, 1400.f, false);

	// Cua kinh mat tien (ben phai cua ra vao)
	Deco(FVector(2.f, W * 0.25f + 40.f, 150.f), FVector(3.f, W * 0.5f - 200.f, 200.f), SkyGlow(0.8f), SkyGlow(1.6f), 0.1f);
	UStaticMeshComponent* Mag = Box(FVector(40.f, W * 0.25f + 40.f, 45.f), FVector(50.f, W * 0.5f - 220.f, 90.f), S(220, 220, 220));
	for (int32 i = 0; i < 10; ++i)
	{
		const float Y = W * 0.25f + 40.f - (W * 0.5f - 240.f) * 0.5f + i * (W * 0.5f - 240.f) / 9.f;
		Goods(FVector(35.f, Y, 98.f), FVector(22.f, 20.f, 16.f), R.RandRange(0, 15));
	}
	Use(Mag, ETokyoUseKind::Shop, TokyoMenu::KonbiniGoods, TEXT("Kệ tạp chí & đồ dùng"));

	// Quay thu ngan ben phai
	const float CY = W * 0.5f - 170.f;
	UStaticMeshComponent* Counter = Box(FVector(520.f, CY, 50.f), FVector(500.f, 60.f, 100.f), S(245, 245, 245), 0.4f);
	Deco(FVector(520.f, CY - 31.f, 70.f), FVector(500.f, 2.f, 12.f), Band, Band * 0.4f);
	Deco(FVector(420.f, CY, 115.f), FVector(32.f, 36.f, 30.f), S(40, 40, 44), FLinearColor(0.1f, 0.3f, 0.5f));
	UStaticMeshComponent* Hot = Box(FVector(650.f, CY, 125.f), FVector(90.f, 46.f, 50.f), S(240, 200, 140), 0.15f, 0.f,
		FLinearColor(2.2f, 1.4f, 0.6f));
	for (int32 i = 0; i < 6; ++i)
	{
		Goods(FVector(620.f + (i % 3) * 28.f, CY - 5.f, 108.f + (i / 3) * 18.f), FVector(20.f, 16.f, 10.f), 2 + (i % 2) * 9);
	}
	ShelfRow(R, 260.f, 780.f, W * 0.5f - 8.f, 200.f, -1);
	Use(Counter, ETokyoUseKind::Shop, TokyoMenu::KonbiniGoods, TEXT("Quầy thu ngân"));
	Use(Hot, ETokyoUseKind::Shop, TokyoMenu::KonbiniFood, TEXT("Tủ đồ nóng (karaage, bánh bao)"));

	// Hai day ke giua
	UStaticMeshComponent* Food = ShelfRow(R, 380.f, 1060.f, -230.f, 150.f, 0);
	UStaticMeshComponent* Daily = ShelfRow(R, 380.f, 1060.f, 40.f, 150.f, 0);
	Use(Food, ETokyoUseKind::Shop, TokyoMenu::KonbiniFood, TEXT("Kệ đồ ăn"));
	Use(Daily, ETokyoUseKind::Shop, TokyoMenu::KonbiniGoods, TEXT("Kệ đồ dùng"));

	// Tu mat com hop / onigiri doc tuong trai
	const float FY = -W * 0.5f + 40.f;
	UStaticMeshComponent* Chill = Box(FVector(760.f, FY, 70.f), FVector(720.f, 80.f, 140.f), S(235, 235, 235), 0.3f);
	Deco(FVector(760.f, FY + 2.f, 175.f), FVector(720.f, 70.f, 6.f), FLinearColor::White, FLinearColor(4.f, 4.f, 4.2f));
	for (int32 Lv = 0; Lv < 3; ++Lv)
	{
		for (int32 i = 0; i < 22; ++i)
		{
			Goods(FVector(420.f + i * 31.f, FY + 30.f, 92.f + Lv * 18.f), FVector(26.f, 18.f, 8.f), R.RandRange(0, 15));
		}
	}
	Use(Chill, ETokyoUseKind::Shop, TokyoMenu::KonbiniFood, TEXT("Tủ cơm hộp & onigiri"));

	// Tu do uong o tuong cuoi
	const float FX = L - 38.f;
	const float Y0 = -W * 0.5f + 140.f;
	const float Y1 = W * 0.5f - 240.f;
	UStaticMeshComponent* Fridge = Box(FVector(FX, (Y0 + Y1) * 0.5f, 105.f), FVector(76.f, Y1 - Y0, 210.f), S(50, 52, 56), 0.4f, 0.4f);
	Deco(FVector(FX - 37.f, (Y0 + Y1) * 0.5f, 105.f), FVector(2.f, Y1 - Y0, 200.f), FLinearColor::White, FLinearColor(3.f, 3.2f, 3.5f));
	const int32 Cols = FMath::FloorToInt((Y1 - Y0) / 16.f);
	for (int32 Lv = 0; Lv < 5; ++Lv)
	{
		for (int32 i = 0; i < Cols; ++i)
		{
			Goods(FVector(FX - 46.f, Y0 + 8.f + i * 16.f, 22.f + Lv * 38.f + 12.f), FVector(10.f, 10.f, 24.f),
				(i / 4 + Lv * 3 + Door.Seed) % NumGoodsColors);
		}
		Deco(FVector(FX - 46.f, (Y0 + Y1) * 0.5f, 21.f + Lv * 38.f), FVector(22.f, Y1 - Y0, 2.f), S(200, 200, 205));
	}
	Use(Fridge, ETokyoUseKind::Shop, TokyoMenu::KonbiniDrink, TEXT("Tủ đồ uống"));

	// ATM goc phai trong
	UStaticMeshComponent* Atm = Box(FVector(L - 50.f, W * 0.5f - 110.f, 80.f), FVector(60.f, 70.f, 160.f), S(200, 205, 210), 0.35f, 0.4f);
	Deco(FVector(L - 81.f, W * 0.5f - 110.f, 120.f), FVector(2.f, 40.f, 30.f), S(20, 40, 60), FLinearColor(0.4f, 1.f, 1.6f));
	Label(FVector(L - 82.f, W * 0.5f - 110.f, 148.f), 180.f, TEXT("ATM"), 14.f, FColor(30, 60, 160));
	Use(Atm, ETokyoUseKind::ATM, 0, TEXT("ATM (rút tiền mặt)"));

	// Thung rac phan loai canh cua va vai thung hang
	for (int32 i = 0; i < 3; ++i)
	{
		Prop(CubeMesh, FVector(40.f, -110.f - i * 42.f, 41.f), FVector(36.f, 36.f, 80.f), GoodsPalette[(i * 5) % NumGoodsColors], 3.f);
	}
	Prop(CubeMesh, FVector(L - 200.f, -W * 0.5f + 60.f, 16.f), FVector(40.f, 40.f, 30.f), S(190, 150, 100), 2.f);
	Prop(CubeMesh, FVector(L - 140.f, W * 0.5f - 230.f, 16.f), FVector(50.f, 40.f, 30.f), S(190, 150, 100), 2.f);
}

void ATokyoInterior::BuildRestaurant(FRandomStream& R)
{
	const FLinearColor Wood = S(150, 108, 70);
	const FLinearColor Dark = S(70, 45, 30);
	const FLinearColor Warm(1.f, 0.82f, 0.6f);

	if (Door.Sub == 1)
	{
		// Quan ramen: quay dai, ghe dau, may ban ve o cua
		Shell(S(90, 80, 72), S(230, 214, 180), S(110, 80, 55));
		const float CY = W * 0.5f - 150.f;
		UStaticMeshComponent* Counter = Box(FVector(560.f, CY, 52.f), FVector(680.f, 50.f, 104.f), Wood, 0.45f);
		Deco(FVector(560.f, CY + 10.f, 120.f), FVector(680.f, 30.f, 30.f), Dark);
		Deco(FVector(560.f, W * 0.5f - 60.f, 45.f), FVector(680.f, 100.f, 90.f), S(170, 170, 172), Black, 0.3f);
		for (int32 i = 0; i < 4; ++i)
		{
			Cyl(FVector(300.f + i * 160.f, W * 0.5f - 60.f, 115.f), 44.f, 50.f, S(140, 140, 145), 0.3f, 1.f);
			Ball(FVector(300.f + i * 160.f, W * 0.5f - 60.f, 165.f), FVector(40.f, 40.f, 60.f), FLinearColor::White,
				FLinearColor(0.35f, 0.35f, 0.35f));
		}
		for (int32 i = 0; i < 8; ++i)
		{
			Stool(FVector(270.f + i * 80.f, CY - 70.f, 0.f), S(170, 30, 30), 68.f);
		}
		for (int32 i = 0; i < 7; ++i)
		{
			Goods(FVector(280.f + i * 90.f, CY - 12.f, 108.f), FVector(16.f, 16.f, 8.f), 9);
		}
		// Ban nho doc tuong trai
		for (int32 i = 0; i < 3; ++i)
		{
			const float X = 400.f + i * 220.f;
			Box(FVector(X, -W * 0.5f + 40.f, 72.f), FVector(110.f, 60.f, 4.f), Wood, 0.45f);
			Deco(FVector(X, -W * 0.5f + 40.f, 35.f), FVector(8.f, 8.f, 70.f), Dark);
			Stool(FVector(X - 30.f, -W * 0.5f + 110.f, 0.f), S(170, 30, 30), 45.f);
			Stool(FVector(X + 30.f, -W * 0.5f + 110.f, 0.f), S(170, 30, 30), 45.f);
		}
		UStaticMeshComponent* Ticket = Box(FVector(40.f, W * 0.5f - 60.f, 90.f), FVector(56.f, 76.f, 180.f), S(230, 230, 225), 0.4f);
		for (int32 i = 0; i < 12; ++i)
		{
			Deco(FVector(68.f, W * 0.5f - 85.f + (i % 4) * 16.f, 150.f - (i / 4) * 14.f), FVector(2.f, 13.f, 10.f),
				GoodsPalette[(i * 3) % NumGoodsColors], GoodsPalette[(i * 3) % NumGoodsColors] * 0.8f);
		}
		Use(Ticket, ETokyoUseKind::Shop, TokyoMenu::Ramen, TEXT("Máy bán vé ăn (shokken)"));
		Use(Counter, ETokyoUseKind::Shop, TokyoMenu::Ramen, TEXT("Gọi ramen ở quầy"));
		Deco(FVector(L - 2.f, 0.f, 180.f), FVector(3.f, 200.f, 80.f), S(240, 230, 200), FLinearColor(0.3f, 0.25f, 0.15f));
	}
	else if (Door.Sub == 2)
	{
		// Quan sushi bang chuyen
		Shell(S(200, 190, 170), S(240, 236, 225), S(180, 150, 110));
		const float X0 = 320.f, X1 = 880.f, HalfY = 150.f;
		UStaticMeshComponent* Island = Box(FVector((X0 + X1) * 0.5f, 0.f, 50.f), FVector(X1 - X0, HalfY * 2.f, 100.f), S(230, 215, 185), 0.4f);
		Deco(FVector((X0 + X1) * 0.5f, 0.f, 101.f), FVector(X1 - X0 + 60.f, HalfY * 2.f + 60.f, 2.f), S(120, 120, 125), Black, 0.3f);
		Deco(FVector((X0 + X1) * 0.5f, 0.f, 103.f), FVector(X1 - X0 - 120.f, HalfY * 2.f - 120.f, 4.f), S(200, 200, 200));
		// Dia sushi tren bang chuyen
		for (int32 i = 0; i < 28; ++i)
		{
			const float T = i / 28.f;
			const float Per = 2.f * ((X1 - X0) + 2.f * HalfY);
			float D = T * Per;
			FVector P;
			if (D < X1 - X0) { P = FVector(X0 + D, -HalfY - 15.f, 0.f); }
			else if ((D -= (X1 - X0)) < 2.f * HalfY) { P = FVector(X1 + 15.f, -HalfY + D, 0.f); }
			else if ((D -= 2.f * HalfY) < X1 - X0) { P = FVector(X1 - D, HalfY + 15.f, 0.f); }
			else { D -= (X1 - X0); P = FVector(X0 - 15.f, HalfY - D, 0.f); }
			const FLinearColor Plate = GoodsPalette[(i * 7) % NumGoodsColors];
			Deco(P + FVector(0.f, 0.f, 104.f), FVector(16.f, 16.f, 2.f), Plate);
			Deco(P + FVector(0.f, 0.f, 108.f), FVector(10.f, 5.f, 4.f), i % 3 == 0 ? S(250, 120, 90) : S(240, 240, 235));
		}
		for (int32 i = 0; i < 7; ++i)
		{
			Stool(FVector(X0 + 30.f + i * 80.f, -HalfY - 90.f, 0.f), S(120, 80, 50), 60.f);
			Stool(FVector(X0 + 30.f + i * 80.f, HalfY + 90.f, 0.f), S(120, 80, 50), 60.f);
		}
		Deco(FVector((X0 + X1) * 0.5f, 0.f, 160.f), FVector(80.f, 60.f, 100.f), S(245, 245, 245));
		UStaticMeshComponent* Menu = Box(FVector(L - 6.f, 0.f, 170.f), FVector(8.f, 300.f, 90.f), S(240, 235, 220), 0.6f, 0.f,
			FLinearColor(0.4f, 0.38f, 0.32f));
		Use(Island, ETokyoUseKind::Shop, TokyoMenu::Sushi, TEXT("Gọi sushi"));
		Use(Menu, ETokyoUseKind::Shop, TokyoMenu::Sushi, TEXT("Xem bảng sushi"));
	}
	else
	{
		// Quan com teishoku
		Shell(S(140, 100, 66), S(236, 226, 205), S(200, 180, 150));
		for (int32 Row = 0; Row < 2; ++Row)
		{
			for (int32 Col = 0; Col < 2; ++Col)
			{
				TableWithChairs(R, FVector(380.f + Col * 280.f, Row == 0 ? -200.f : 200.f, 0.f), false, Wood, 4);
			}
		}
		UStaticMeshComponent* Counter = Box(FVector(L - 90.f, 0.f, 55.f), FVector(60.f, W - 260.f, 110.f), Wood, 0.45f);
		Deco(FVector(L - 40.f, 0.f, 230.f), FVector(4.f, W - 260.f, 60.f), S(40, 40, 120));
		for (int32 i = 0; i < 6; ++i)
		{
			Deco(FVector(L - 3.f, -W * 0.5f + 180.f + i * ((W - 360.f) / 5.f), 180.f), FVector(3.f, 40.f, 50.f),
				S(250, 248, 240), FLinearColor(0.25f, 0.24f, 0.2f));
		}
		UStaticMeshComponent* Sample = Box(FVector(45.f, W * 0.5f - 120.f, 70.f), FVector(60.f, 160.f, 140.f), S(240, 240, 240), 0.1f, 0.f,
			FLinearColor(0.8f, 0.75f, 0.6f));
		for (int32 i = 0; i < 6; ++i)
		{
			Goods(FVector(18.f, W * 0.5f - 180.f + i * 24.f, 145.f), FVector(14.f, 18.f, 10.f), R.RandRange(0, 15));
		}
		Use(Counter, ETokyoUseKind::Shop, TokyoMenu::Teishoku, TEXT("Gọi món ở quầy"));
		Use(Sample, ETokyoUseKind::Look, 0, TEXT("Tủ mẫu món ăn"),
			TEXT("Mẫu món ăn bằng nhựa (sampuru) giống hệt đồ thật, giúp khách chọn món không cần đọc thực đơn."));
	}

	for (int32 i = 0; i < 3; ++i)
	{
		const FVector P(250.f + i * (L - 400.f) / 2.f, 0.f, H - 50.f);
		Ball(P, FVector(36.f, 36.f, 30.f), Warm, FLinearColor(3.f, 2.2f, 1.2f));
		Deco(P + FVector(0.f, 0.f, 30.f), FVector(1.f, 1.f, 40.f), S(30, 30, 30));
	}
	Lamp(FVector(L * 0.35f, 0.f, H - 70.f), Warm, 4500.f, 1200.f, true);
	Lamp(FVector(L * 0.75f, 0.f, H - 70.f), Warm, 3500.f, 1100.f, false);
	// Rem noren o cua bep
	for (int32 i = 0; i < 3; ++i)
	{
		Deco(FVector(L - 4.f, -60.f + i * 40.f, H - 50.f), FVector(2.f, 38.f, 80.f), S(30, 50, 110));
	}
}

void ATokyoInterior::BuildCafe(FRandomStream& R)
{
	const FLinearColor Wood = S(160, 115, 75);
	const FLinearColor Warm(1.f, 0.8f, 0.55f);
	Shell(S(120, 85, 58), S(176, 120, 92), S(60, 45, 38));

	UStaticMeshComponent* Counter = Box(FVector(L - 140.f, 40.f, 52.f), FVector(70.f, W - 260.f, 104.f), S(70, 50, 38), 0.4f);
	Deco(FVector(L - 140.f, 40.f, 106.f), FVector(76.f, W - 254.f, 4.f), S(220, 220, 215), Black, 0.25f);
	Box(FVector(L - 140.f, 140.f, 132.f), FVector(50.f, 70.f, 48.f), S(190, 192, 196), 0.2f, 1.f);
	UStaticMeshComponent* Case = Box(FVector(L - 140.f, -150.f, 130.f), FVector(60.f, 120.f, 46.f), S(230, 220, 200), 0.1f, 0.f,
		FLinearColor(1.6f, 1.2f, 0.8f));
	for (int32 i = 0; i < 8; ++i)
	{
		Goods(FVector(L - 150.f + (i % 2) * 20.f, -195.f + (i / 2) * 28.f, 118.f), FVector(16.f, 20.f, 10.f), (i % 2) ? 2 : 11);
	}
	UStaticMeshComponent* Board = Box(FVector(L - 4.f, 40.f, 200.f), FVector(6.f, 300.f, 110.f), S(25, 28, 26), 0.8f);
	Label(FVector(L - 9.f, 40.f, 232.f), 180.f, TEXT("MENU"), 24.f, FColor(240, 235, 220));
	for (int32 i = 0; i < 5; ++i)
	{
		Deco(FVector(L - 8.f, 40.f, 210.f - i * 16.f), FVector(1.f, 180.f, 3.f), S(220, 215, 200));
	}
	Use(Counter, ETokyoUseKind::Shop, TokyoMenu::Cafe, TEXT("Gọi đồ uống"));
	Use(Case, ETokyoUseKind::Shop, TokyoMenu::Cafe, TEXT("Tủ bánh ngọt"));
	Use(Board, ETokyoUseKind::Shop, TokyoMenu::Cafe, TEXT("Xem thực đơn"));

	for (int32 i = 0; i < 4; ++i)
	{
		TableWithChairs(R, FVector(300.f + (i % 2) * 250.f, i < 2 ? -170.f : 170.f, 0.f), true, Wood, 2);
	}
	// Sofa doc tuong phai
	Box(FVector(560.f, W * 0.5f - 35.f, 22.f), FVector(360.f, 60.f, 44.f), S(90, 60, 45), 0.9f);
	Box(FVector(560.f, W * 0.5f - 8.f, 60.f), FVector(360.f, 14.f, 80.f), S(90, 60, 45), 0.9f);
	Window(330.f, false, 200.f, 100.f, 150.f);
	Window(300.f, true, 180.f, 100.f, 150.f);

	// Chau cay (nhac len duoc)
	for (int32 i = 0; i < 2; ++i)
	{
		UStaticMeshComponent* Pot = Prop(CylinderMesh, FVector(L - 260.f, i == 0 ? -W * 0.5f + 40.f : W * 0.5f - 120.f, 21.f),
			FVector(36.f, 36.f, 40.f), S(200, 190, 175), 8.f);
		AttachBit(this, Pot, SphereMesh, FVector(0.f, 0.f, 55.f), FVector(70.f, 70.f, 90.f), Mat(S(50, 110, 50), 0.8f, 0.f, Black));
	}
	for (int32 i = 0; i < 4; ++i)
	{
		const FVector P(300.f + (i % 2) * 250.f, i < 2 ? -170.f : 170.f, H - 80.f);
		Ball(P, FVector(30.f, 30.f, 22.f), Warm, FLinearColor(4.f, 2.8f, 1.4f));
		Deco(P + FVector(0.f, 0.f, 40.f), FVector(1.f, 1.f, 70.f), S(20, 20, 20));
	}
	Lamp(FVector(400.f, 0.f, H - 60.f), Warm, 3500.f, 1000.f, true);
	Lamp(FVector(L - 220.f, 40.f, H - 50.f), Warm, 2500.f, 800.f, false);
}

void ATokyoInterior::BuildIzakaya(FRandomStream& R)
{
	const FLinearColor Wood = S(120, 82, 50);
	const FLinearColor Dark = S(55, 36, 24);
	Shell(S(70, 55, 42), S(200, 180, 140), S(60, 42, 30));

	// Quay ben trai + ghe dau
	const float CY = -W * 0.5f + 110.f;
	UStaticMeshComponent* Counter = Box(FVector(620.f, CY, 52.f), FVector(640.f, 56.f, 104.f), Wood, 0.4f);
	Deco(FVector(620.f, -W * 0.5f + 30.f, 45.f), FVector(640.f, 60.f, 90.f), Dark);
	for (int32 i = 0; i < 7; ++i)
	{
		Stool(FVector(340.f + i * 90.f, CY + 75.f, 0.f), Dark, 66.f);
		if (R.FRand() < 0.6f)
		{
			Cyl(FVector(340.f + i * 90.f, CY + 10.f, 112.f), 8.f, 16.f, S(240, 200, 80), 0.2f, 0.f, FLinearColor(0.3f, 0.2f, 0.05f));
		}
	}
	// The menu treo tuong (tanzaku)
	for (int32 i = 0; i < 16; ++i)
	{
		Deco(FVector(320.f + i * 40.f, -W * 0.5f + 2.f, 200.f), FVector(28.f, 2.f, 60.f), S(245, 240, 225),
			FLinearColor(0.15f, 0.14f, 0.12f));
	}
	Use(Counter, ETokyoUseKind::Shop, TokyoMenu::Izakaya, TEXT("Gọi món (izakaya)"));

	// San chieu cao (koagari) ben phai voi ban thap va dem ngoi
	const float PX = 650.f, PY = W * 0.5f - 160.f;
	Box(FVector(PX, PY, 15.f), FVector(720.f, 300.f, 30.f), S(196, 186, 120), 0.9f);
	for (int32 i = 0; i < 4; ++i)
	{
		Deco(FVector(PX - 360.f + 180.f * i + 90.f, PY, 30.5f), FVector(2.f, 300.f, 1.f), S(40, 60, 40));
	}
	for (int32 i = 0; i < 2; ++i)
	{
		const float X = PX - 180.f + i * 360.f;
		UStaticMeshComponent* Low = Box(FVector(X, PY, 50.f), FVector(150.f, 80.f, 6.f), Wood, 0.4f);
		Deco(FVector(X, PY, 39.f), FVector(130.f, 60.f, 16.f), Dark);
		for (int32 k = 0; k < 4; ++k)
		{
			const float SX = X + ((k & 1) ? 40.f : -40.f);
			const float SY = PY + ((k & 2) ? 70.f : -70.f);
			Prop(CubeMesh, FVector(SX, SY, 36.f), FVector(50.f, 50.f, 8.f), k % 2 ? S(150, 40, 40) : S(40, 50, 110), 1.f);
		}
		Use(Low, ETokyoUseKind::Shop, TokyoMenu::Izakaya, TEXT("Gọi món (izakaya)"));
	}

	// Den long do
	for (int32 i = 0; i < 6; ++i)
	{
		const FVector P(250.f + i * 140.f, i % 2 ? 60.f : -20.f, H - 60.f);
		Ball(P, FVector(34.f, 34.f, 48.f), S(220, 40, 30), FLinearColor(4.f, 0.8f, 0.3f));
		Deco(P + FVector(0.f, 0.f, 26.f), FVector(20.f, 20.f, 4.f), Black);
		Deco(P + FVector(0.f, 0.f, -26.f), FVector(20.f, 20.f, 4.f), Black);
	}
	Lamp(FVector(450.f, 20.f, H - 80.f), FLinearColor(1.f, 0.6f, 0.4f), 3000.f, 900.f, true);
	Lamp(FVector(800.f, 20.f, H - 80.f), FLinearColor(1.f, 0.6f, 0.4f), 2500.f, 900.f, false);
	// Thung bia lam ban dung
	for (int32 i = 0; i < 2; ++i)
	{
		Prop(CylinderMesh, FVector(150.f, W * 0.5f - 60.f - i * 50.f, 30.f), FVector(40.f, 40.f, 58.f), S(200, 200, 205), 12.f);
	}
}

void ATokyoInterior::BuildKaraoke(FRandomStream& R)
{
	const FLinearColor Wall = (Door.Seed % 2) ? S(60, 30, 90) : S(25, 45, 90);
	Shell(S(40, 28, 55), Wall, S(20, 18, 28));
	// Hoa van tham
	for (int32 i = 0; i < 18; ++i)
	{
		Deco(FVector(R.FRandRange(120.f, L - 80.f), R.FRandRange(-W * 0.5f + 40.f, W * 0.5f - 40.f), 0.5f),
			FVector(R.FRandRange(20.f, 60.f), R.FRandRange(4.f, 10.f), 1.f), GoodsPalette[R.RandRange(0, NumGoodsColors - 1)] * 0.4f);
	}

	UStaticMeshComponent* Screen = Box(FVector(L - 6.f, 0.f, 150.f), FVector(6.f, 260.f, 150.f), S(20, 30, 60), 0.2f, 0.f,
		FLinearColor(0.6f, 1.2f, 2.6f));
	UStaticMeshComponent* Machine = Box(FVector(L - 40.f, 0.f, 35.f), FVector(60.f, 120.f, 70.f), S(30, 30, 34), 0.3f, 0.4f);
	Deco(FVector(L - 71.f, 0.f, 50.f), FVector(2.f, 80.f, 10.f), FLinearColor::White, FLinearColor(3.f, 0.4f, 2.f));
	Use(Screen, ETokyoUseKind::Karaoke, 0, TEXT("Hát karaoke (¥600)"));
	Use(Machine, ETokyoUseKind::Karaoke, 0, TEXT("Hát karaoke (¥600)"));

	// Sofa chu U
	const FLinearColor Sofa = S(150, 30, 60);
	Box(FVector(L * 0.5f + 40.f, -W * 0.5f + 35.f, 22.f), FVector(L - 220.f, 60.f, 44.f), Sofa, 0.9f);
	Box(FVector(L * 0.5f + 40.f, -W * 0.5f + 8.f, 65.f), FVector(L - 220.f, 14.f, 90.f), Sofa, 0.9f);
	Box(FVector(L * 0.5f + 40.f, W * 0.5f - 35.f, 22.f), FVector(L - 220.f, 60.f, 44.f), Sofa, 0.9f);
	Box(FVector(L * 0.5f + 40.f, W * 0.5f - 8.f, 65.f), FVector(L - 220.f, 14.f, 90.f), Sofa, 0.9f);
	Box(FVector(L * 0.5f + 40.f, 0.f, 36.f), FVector(220.f, 110.f, 6.f), S(20, 20, 24), 0.1f);
	Deco(FVector(L * 0.5f + 40.f, 0.f, 17.f), FVector(200.f, 90.f, 34.f), S(15, 15, 18));
	Prop(CylinderMesh, FVector(L * 0.5f, -20.f, 51.f), FVector(6.f, 6.f, 22.f), S(40, 40, 40), 0.3f);
	Prop(CylinderMesh, FVector(L * 0.5f + 40.f, 20.f, 51.f), FVector(6.f, 6.f, 22.f), S(200, 200, 205), 0.3f);
	Prop(CylinderMesh, FVector(L * 0.5f + 90.f, 0.f, 42.f), FVector(26.f, 26.f, 5.f), S(220, 170, 40), 0.4f);
	UStaticMeshComponent* Phone = Box(FVector(60.f, W * 0.5f - 4.f, 140.f), FVector(16.f, 6.f, 24.f), S(230, 230, 230));
	Use(Phone, ETokyoUseKind::Look, 0, TEXT("Điện thoại gọi quầy"),
		TEXT("Phòng karaoke ở Nhật thường có điện thoại để gọi thêm đồ uống, và gọi báo khi hết giờ."));

	// Den dua quay
	Ball(FVector(L * 0.5f, 0.f, H - 30.f), FVector(30.f, 30.f, 30.f), S(220, 220, 230), FLinearColor(0.5f, 0.5f, 0.6f), 0.1f);
	Lamp(FVector(L * 0.3f, -100.f, H - 40.f), FLinearColor(1.f, 0.2f, 0.8f), 1500.f, 700.f, false);
	Lamp(FVector(L * 0.7f, 100.f, H - 40.f), FLinearColor(0.2f, 0.6f, 1.f), 1500.f, 700.f, false);
	Lamp(FVector(L * 0.5f, 0.f, H - 60.f), FLinearColor(1.f, 0.9f, 0.8f), 900.f, 700.f, true);
}

void ATokyoInterior::BuildShop(FRandomStream& R)
{
	Shell(S(190, 160, 120), S(245, 242, 235), S(240, 238, 232));
	for (int32 i = 0; i < 4; ++i)
	{
		Deco(FVector(200.f + i * (L - 300.f) / 3.f, 0.f, H - 3.f), FVector(160.f, 160.f, 4.f), FLinearColor::White,
			FLinearColor(4.f, 3.7f, 3.2f));
	}
	Lamp(FVector(L * 0.35f, 0.f, H - 40.f), FLinearColor(1.f, 0.92f, 0.82f), 5000.f, 1300.f, true);
	Lamp(FVector(L * 0.75f, 0.f, H - 40.f), FLinearColor(1.f, 0.92f, 0.82f), 4000.f, 1200.f, false);

	UStaticMeshComponent* Left = ShelfRow(R, 260.f, L - 80.f, -W * 0.5f + 6.f, 190.f, 1);
	UStaticMeshComponent* Right = ShelfRow(R, 480.f, L - 80.f, W * 0.5f - 6.f, 190.f, -1);
	Use(Left, ETokyoUseKind::Shop, TokyoMenu::Souvenir, TEXT("Kệ quà lưu niệm"));
	Use(Right, ETokyoUseKind::Shop, TokyoMenu::Souvenir, TEXT("Kệ quà lưu niệm"));

	// Ban trung bay giua phong
	for (int32 i = 0; i < 3; ++i)
	{
		const float X = 380.f + i * 230.f;
		UStaticMeshComponent* Table = Box(FVector(X, 0.f, 40.f), FVector(160.f, 100.f, 80.f), S(170, 120, 80), 0.5f);
		for (int32 k = 0; k < 8; ++k)
		{
			if (i == 1 && k < 4)
			{
				// Bup be Daruma do
				Ball(FVector(X - 55.f + k * 36.f, -20.f, 95.f), FVector(26.f, 26.f, 30.f), S(200, 30, 25));
				continue;
			}
			Goods(FVector(X - 60.f + (k % 4) * 40.f, k < 4 ? -25.f : 25.f, 80.f + 6.f), FVector(28.f, 30.f, 12.f), R.RandRange(0, 15));
		}
		Use(Table, ETokyoUseKind::Shop, TokyoMenu::Souvenir, TEXT("Bàn quà lưu niệm"));
	}
	// Gia buu thiep xoay
	UStaticMeshComponent* Rack = Cyl(FVector(L - 180.f, 160.f, 85.f), 50.f, 170.f, S(200, 200, 205), 0.3f, 0.6f);
	for (int32 i = 0; i < 16; ++i)
	{
		const float A = (i % 4) * 90.f;
		const FVector Dir = FRotator(0.f, A, 0.f).Vector();
		const FVector P = FVector(L - 180.f, 160.f, 50.f + (i / 4) * 30.f) + Dir * 26.f;
		const bool bAlongX = FMath::Abs(Dir.X) > 0.5f;
		Goods(P, FVector(bAlongX ? 2.f : 18.f, bAlongX ? 18.f : 2.f, 24.f), R.RandRange(0, 15));
	}
	Use(Rack, ETokyoUseKind::Shop, TokyoMenu::Souvenir, TEXT("Giá bưu thiếp"));

	// Quay tinh tien canh cua
	UStaticMeshComponent* Till = Box(FVector(200.f, W * 0.5f - 120.f, 50.f), FVector(200.f, 70.f, 100.f), S(150, 100, 60), 0.5f);
	Deco(FVector(200.f, W * 0.5f - 120.f, 115.f), FVector(30.f, 30.f, 30.f), S(40, 40, 44));
	Use(Till, ETokyoUseKind::Shop, TokyoMenu::Souvenir, TEXT("Quầy tính tiền"));
	// Den long giay trang tri
	for (int32 i = 0; i < 4; ++i)
	{
		Ball(FVector(300.f + i * 220.f, 0.f, H - 70.f), FVector(40.f, 40.f, 55.f), S(250, 240, 220), FLinearColor(1.5f, 1.2f, 0.8f));
	}
	Prop(CubeMesh, FVector(L - 120.f, -120.f, 21.f), FVector(50.f, 40.f, 40.f), S(190, 150, 100), 3.f);
}

void ATokyoInterior::BuildBank(FRandomStream& R)
{
	Shell(S(188, 184, 176), S(236, 236, 232), S(245, 245, 245));
	for (int32 i = 0; i < 4; ++i)
	{
		Deco(FVector(200.f + i * (L - 300.f) / 3.f, 0.f, H - 3.f), FVector(240.f, 40.f, 4.f), FLinearColor::White,
			FLinearColor(5.f, 5.f, 5.2f));
	}
	Lamp(FVector(L * 0.4f, 0.f, H - 50.f), FLinearColor(0.95f, 0.97f, 1.f), 5500.f, 1400.f, true);
	Lamp(FVector(L * 0.8f, 0.f, H - 50.f), FLinearColor(0.95f, 0.97f, 1.f), 4500.f, 1200.f, false);

	// Goc ATM ben phai
	const float AY = W * 0.5f - 40.f;
	Label(FVector(350.f, W * 0.5f - 3.f, 245.f), -90.f, TEXT("ATM"), 30.f, FColor(20, 80, 170));
	for (int32 i = 0; i < 3; ++i)
	{
		const float X = 230.f + i * 110.f;
		UStaticMeshComponent* Atm = Box(FVector(X, AY, 80.f), FVector(80.f, 60.f, 160.f), S(210, 214, 220), 0.3f, 0.5f, Black, 0.f);
		Deco(FVector(X, AY - 31.f, 118.f), FVector(40.f, 2.f, 30.f), S(20, 40, 60), FLinearColor(0.4f, 1.f, 1.6f));
		Deco(FVector(X, AY - 34.f, 95.f), FVector(50.f, 8.f, 3.f), S(80, 80, 85));
		Use(Atm, ETokyoUseKind::ATM, 0, TEXT("ATM (rút tiền mặt)"));
	}

	// Quay giao dich voi vach kinh
	const float TX = L - 260.f;
	Box(FVector(TX, -60.f, 55.f), FVector(60.f, W - 260.f, 110.f), S(160, 130, 100), 0.4f);
	Deco(FVector(TX, -60.f, 160.f), FVector(4.f, W - 260.f, 100.f), S(200, 225, 235), FLinearColor(0.12f, 0.16f, 0.2f), 0.05f);
	for (int32 i = 0; i < 4; ++i)
	{
		Chair(FVector(TX + 90.f, -W * 0.5f + 200.f + i * 140.f, 0.f), 180.f, S(40, 60, 100));
	}
	// Ghe cho
	for (int32 Row = 0; Row < 2; ++Row)
	{
		Box(FVector(500.f + Row * 160.f, -120.f, 22.f), FVector(50.f, 300.f, 44.f), S(40, 70, 130), 0.8f);
		Deco(FVector(480.f + Row * 160.f, -120.f, 60.f), FVector(10.f, 300.f, 40.f), S(40, 70, 130), Black, 0.8f);
	}
	UStaticMeshComponent* Num = Box(FVector(220.f, -W * 0.5f + 280.f, 65.f), FVector(40.f, 40.f, 130.f), S(230, 230, 230));
	Deco(FVector(199.f, -W * 0.5f + 280.f, 110.f), FVector(2.f, 24.f, 16.f), S(30, 30, 30), FLinearColor(1.5f, 0.3f, 0.2f));
	Use(Num, ETokyoUseKind::Look, 0, TEXT("Máy lấy số thứ tự"),
		TEXT("Lấy số rồi ngồi chờ gọi tên — người Nhật xếp hàng rất trật tự. Muốn rút tiền thì dùng ATM bên phải."));
	UStaticMeshComponent* Pot = Prop(CylinderMesh, FVector(L - 80.f, W * 0.5f - 80.f, 26.f), FVector(40.f, 40.f, 50.f), S(220, 220, 215), 9.f);
	AttachBit(this, Pot, SphereMesh, FVector(0.f, 0.f, 70.f), FVector(70.f, 70.f, 110.f), Mat(S(40, 100, 45), 0.8f, 0.f, Black));
}

void ATokyoInterior::BuildShrine(FRandomStream& R)
{
	// San den ngoai troi: "bau troi" la tran phat sang theo gio, tuong la rung cay.
	const FLinearColor Gravel = S(186, 180, 168);
	const FLinearColor Forest = S(36, 62, 36);
	const FLinearColor Vermilion = S(205, 60, 30);
	const FLinearColor Stone = S(150, 148, 140);
	const FLinearColor Wood = S(120, 85, 55);
	Shell(Gravel, Forest, Forest, false);
	Box(FVector(L * 0.5f, 0.f, H + 10.f), FVector(L + 40.f, W + 40.f, 20.f), SkyGlow(0.9f), 0.9f, 0.f, SkyGlow(1.8f));
	if (Night < 0.5f)
	{
		Lamp(FVector(L * 0.45f, -W * 0.3f, H - 150.f), FLinearColor(1.f, 0.95f, 0.85f), 400000.f, 5000.f, true);
	}
	else
	{
		Lamp(FVector(L * 0.5f, 0.f, H - 200.f), FLinearColor(0.5f, 0.6f, 1.f), 20000.f, 4000.f, false);
	}

	// Loi di lat da
	for (int32 i = 0; i < 18; ++i)
	{
		const float X = 160.f + i * ((L - 900.f) / 17.f);
		Box(FVector(X, 0.f, 1.5f), FVector(90.f, 180.f, 3.f), Stone * R.FRandRange(0.9f, 1.1f), 0.8f);
	}

	// Cong torii
	const float TX = 380.f;
	Cyl(FVector(TX, -210.f, 230.f), 42.f, 460.f, Vermilion, 0.5f);
	Cyl(FVector(TX, 210.f, 230.f), 42.f, 460.f, Vermilion, 0.5f);
	Box(FVector(TX, 0.f, 400.f), FVector(30.f, 500.f, 26.f), Vermilion, 0.5f);
	Box(FVector(TX, 0.f, 475.f), FVector(50.f, 600.f, 30.f), S(30, 26, 24), 0.6f);
	Box(FVector(TX, 0.f, 452.f), FVector(40.f, 540.f, 16.f), Vermilion, 0.5f);
	Deco(FVector(TX, 0.f, 430.f), FVector(10.f, 40.f, 40.f), S(30, 26, 24));
	Cyl(FVector(TX, -210.f, 12.f), 56.f, 24.f, S(30, 26, 24), 0.6f);
	Cyl(FVector(TX, 210.f, 12.f), 56.f, 24.f, S(30, 26, 24), 0.6f);

	// Temizuya (rua tay)
	const FVector TZ(780.f, -480.f, 0.f);
	for (int32 i = 0; i < 4; ++i)
	{
		Cyl(TZ + FVector((i & 1) ? 110.f : -110.f, (i & 2) ? 80.f : -80.f, 130.f), 16.f, 260.f, Wood, 0.6f);
	}
	Box(TZ + FVector(0.f, 0.f, 272.f), FVector(300.f, 230.f, 24.f), S(50, 40, 34), 0.7f);
	UStaticMeshComponent* Basin = Box(TZ + FVector(0.f, 0.f, 40.f), FVector(160.f, 80.f, 80.f), Stone, 0.7f);
	Deco(TZ + FVector(0.f, 0.f, 80.5f), FVector(140.f, 60.f, 1.f), S(60, 110, 140), FLinearColor(0.02f, 0.05f, 0.08f), 0.02f);
	for (int32 i = 0; i < 4; ++i)
	{
		Deco(TZ + FVector(-45.f + i * 30.f, 30.f, 86.f), FVector(3.f, 3.f, 40.f), Wood);
	}
	Use(Basin, ETokyoUseKind::Purify, 0, TEXT("Rửa tay ở temizuya"));

	// Quay omikuji va gia buoc que
	const FVector OM(900.f, 480.f, 0.f);
	UStaticMeshComponent* Kuji = Box(OM + FVector(0.f, 0.f, 55.f), FVector(90.f, 160.f, 110.f), FLinearColor::White, 0.6f);
	Deco(OM + FVector(-46.f, 0.f, 90.f), FVector(2.f, 150.f, 30.f), Vermilion);
	Cyl(OM + FVector(0.f, -40.f, 130.f), 24.f, 40.f, S(170, 120, 60), 0.5f);
	Use(Kuji, ETokyoUseKind::Omikuji, 0, TEXT("Rút quẻ omikuji (¥100)"));
	const FVector Tie(1150.f, 520.f, 0.f);
	Deco(Tie + FVector(0.f, -110.f, 80.f), FVector(8.f, 8.f, 160.f), Wood);
	Deco(Tie + FVector(0.f, 110.f, 80.f), FVector(8.f, 8.f, 160.f), Wood);
	for (int32 Lv = 0; Lv < 3; ++Lv)
	{
		Deco(Tie + FVector(0.f, 0.f, 70.f + Lv * 35.f), FVector(4.f, 220.f, 3.f), S(60, 60, 60));
		for (int32 i = 0; i < 18; ++i)
		{
			Goods(Tie + FVector(0.f, -100.f + i * 11.5f + R.FRandRange(-3.f, 3.f), 64.f + Lv * 35.f), FVector(3.f, 4.f, 10.f), 9);
		}
	}

	// Gia treo ema
	const FVector EM(1500.f, 520.f, 0.f);
	UStaticMeshComponent* EmaRack = Box(EM + FVector(0.f, 0.f, 90.f), FVector(12.f, 260.f, 140.f), Wood, 0.7f);
	Box(EM + FVector(0.f, 0.f, 168.f), FVector(50.f, 290.f, 14.f), S(50, 40, 34), 0.7f);
	for (int32 i = 0; i < 40; ++i)
	{
		Goods(EM + FVector(-8.f, -115.f + (i % 10) * 25.f + R.FRandRange(-3.f, 3.f), 60.f + (i / 10) * 30.f),
			FVector(2.f, 18.f, 14.f), 14);
	}
	Use(EmaRack, ETokyoUseKind::Look, 0, TEXT("Giá treo ema"),
		TEXT("Thẻ gỗ ema: người ta viết điều ước (thi đỗ, sức khỏe, tình duyên...) rồi treo lên cho thần linh đọc."));

	// Chinh dien (haiden)
	const float HX = L - 420.f;
	Box(FVector(HX, 0.f, 45.f), FVector(560.f, 900.f, 90.f), Wood * 0.9f, 0.7f);
	for (int32 i = 0; i < 4; ++i)
	{
		const float Top = 90.f - (i + 1) * 18.f;
		Box(FVector(HX - 295.f - i * 30.f, 0.f, Top * 0.5f), FVector(30.f, 300.f, Top), Wood, 0.7f);
	}
	for (int32 i = 0; i < 4; ++i)
	{
		const float Y = -390.f + i * 260.f;
		Cyl(FVector(HX - 240.f, Y, 290.f), 34.f, 400.f, Vermilion, 0.5f);
		Cyl(FVector(HX + 240.f, Y, 290.f), 34.f, 400.f, Vermilion, 0.5f);
	}
	Box(FVector(HX + 200.f, 0.f, 290.f), FVector(20.f, 860.f, 400.f), S(235, 225, 205), 0.8f);
	Box(FVector(HX, -440.f, 290.f), FVector(480.f, 20.f, 400.f), S(235, 225, 205), 0.8f);
	Box(FVector(HX, 440.f, 290.f), FVector(480.f, 20.f, 400.f), S(235, 225, 205), 0.8f);
	{
		// Mai cong hai mai
		UStaticMeshComponent* RoofA = Box(FVector(HX - 170.f, 0.f, 590.f), FVector(420.f, 1100.f, 24.f), S(40, 60, 55), 0.6f, 0.3f);
		UStaticMeshComponent* RoofB = Box(FVector(HX + 170.f, 0.f, 590.f), FVector(420.f, 1100.f, 24.f), S(40, 60, 55), 0.6f, 0.3f);
		RoofA->SetRelativeRotation(FRotator(25.f, 0.f, 0.f));
		RoofB->SetRelativeRotation(FRotator(-25.f, 0.f, 0.f));
		Box(FVector(HX, 0.f, 680.f), FVector(40.f, 1120.f, 30.f), S(30, 30, 30), 0.6f);
	}
	// Hop cung tien, chuong va day thung
	const float SX = HX - 200.f;
	UStaticMeshComponent* Saisen = Box(FVector(SX, 0.f, 130.f), FVector(60.f, 180.f, 80.f), S(110, 75, 45), 0.6f);
	for (int32 i = 0; i < 8; ++i)
	{
		Deco(FVector(SX, -80.f + i * 23.f, 171.f), FVector(56.f, 4.f, 2.f), S(60, 40, 25));
	}
	Ball(FVector(HX - 140.f, 0.f, 440.f), FVector(40.f, 40.f, 40.f), S(200, 160, 60), Black, 0.3f);
	UStaticMeshComponent* Rope = Cyl(FVector(HX - 140.f, 0.f, 300.f), 10.f, 240.f, S(220, 60, 50), 0.8f);
	Deco(FVector(HX - 241.f, 0.f, 380.f), FVector(1.f, 600.f, 30.f), S(230, 215, 170));
	Use(Saisen, ETokyoUseKind::Offering, 0, TEXT("Cầu nguyện (thả đồng ¥5)"));
	Use(Rope, ETokyoUseKind::Offering, 0, TEXT("Rung chuông và cầu nguyện"));

	// Cho su tu da (komainu)
	for (int32 Side = -1; Side <= 1; Side += 2)
	{
		const FVector K(HX - 620.f, Side * 300.f, 0.f);
		Box(K + FVector(0.f, 0.f, 50.f), FVector(80.f, 80.f, 100.f), Stone, 0.8f);
		Ball(K + FVector(0.f, 0.f, 140.f), FVector(70.f, 50.f, 80.f), Stone * 0.9f, Black, 0.9f);
		Ball(K + FVector(-20.f, 0.f, 195.f), FVector(50.f, 46.f, 46.f), Stone * 0.9f, Black, 0.9f);
	}

	// Den da (toro) doc loi di
	for (int32 i = 0; i < 3; ++i)
	{
		for (int32 Side = -1; Side <= 1; Side += 2)
		{
			const FVector P(620.f + i * 380.f, Side * 260.f, 0.f);
			Box(P + FVector(0.f, 0.f, 20.f), FVector(60.f, 60.f, 40.f), Stone, 0.8f);
			Cyl(P + FVector(0.f, 0.f, 80.f), 22.f, 80.f, Stone, 0.8f);
			Box(P + FVector(0.f, 0.f, 140.f), FVector(46.f, 46.f, 40.f), Stone, 0.8f, 0.f, FLinearColor(3.f, 1.8f, 0.6f) * Night);
			Part(ConeMesh, P + FVector(0.f, 0.f, 180.f), FVector(80.f, 80.f, 40.f), Stone * 0.85f, 0.8f);
			if (Night > 0.4f && i != 1)
			{
				Lamp(P + FVector(0.f, 0.f, 145.f), FLinearColor(1.f, 0.7f, 0.35f), 800.f, 700.f, false);
			}
		}
	}

	// Cay co thu va cay thieng co day shimenawa
	for (int32 i = 0; i < 22; ++i)
	{
		const bool bLeft = (i % 2) == 0;
		const float X = 250.f + (i / 2) * ((L - 500.f) / 10.f) + R.FRandRange(-60.f, 60.f);
		const float Y = (bLeft ? -1.f : 1.f) * (W * 0.5f - R.FRandRange(60.f, 160.f));
		const float Ht = R.FRandRange(700.f, 1100.f);
		Cyl(FVector(X, Y, Ht * 0.5f), R.FRandRange(40.f, 70.f), Ht, S(80, 58, 40), 0.9f);
		Ball(FVector(X, Y, Ht), FVector(R.FRandRange(380.f, 520.f), R.FRandRange(380.f, 520.f), R.FRandRange(300.f, 420.f)),
			S(40, 90, 40) * R.FRandRange(0.8f, 1.2f), Black, 0.9f);
	}
	const FVector Sacred(1250.f, -420.f, 0.f);
	Cyl(Sacred + FVector(0.f, 0.f, 600.f), 150.f, 1200.f, S(90, 65, 45), 0.9f);
	Ball(Sacred + FVector(0.f, 0.f, 1150.f), FVector(800.f, 800.f, 500.f), S(45, 95, 45), Black, 0.9f);
	Cyl(Sacred + FVector(0.f, 0.f, 260.f), 164.f, 16.f, S(225, 210, 160), 0.9f);
	for (int32 i = 0; i < 6; ++i)
	{
		const FVector Dir = FRotator(0.f, i * 60.f, 0.f).Vector();
		Deco(Sacred + Dir * 83.f + FVector(0.f, 0.f, 232.f), FVector(4.f, 10.f, 36.f), FLinearColor::White);
	}
	UStaticMeshComponent* SacredHit = Box(Sacred + FVector(0.f, 0.f, 120.f), FVector(150.f, 150.f, 240.f), Wood);
	SacredHit->SetHiddenInGame(true);
	SacredHit->SetCastShadow(false);
	Use(SacredHit, ETokyoUseKind::Look, 0, TEXT("Cây thiêng (shinboku)"),
		TEXT("Sợi dây rơm shimenawa và giấy trắng zigzag đánh dấu nơi linh thiêng. Đừng trèo hay bẻ cành nhé."));

	// Thung go nhac len duoc
	Prop(CubeMesh, FVector(1000.f, -250.f, 21.f), FVector(50.f, 40.f, 40.f), S(170, 130, 90), 6.f);
}

void ATokyoInterior::BuildStation(FRandomStream& R)
{
	Shell(S(170, 170, 168), S(225, 226, 228), S(200, 202, 205));
	for (int32 i = 0; i < 5; ++i)
	{
		const float X = 200.f + i * (L - 350.f) / 4.f;
		Deco(FVector(X, -300.f, H - 3.f), FVector(300.f, 30.f, 4.f), FLinearColor::White, FLinearColor(6.f, 6.f, 6.2f));
		Deco(FVector(X, 300.f, H - 3.f), FVector(300.f, 30.f, 4.f), FLinearColor::White, FLinearColor(6.f, 6.f, 6.2f));
	}
	Lamp(FVector(L * 0.3f, 0.f, H - 60.f), FLinearColor(0.95f, 0.97f, 1.f), 9000.f, 1800.f, true);
	Lamp(FVector(L * 0.75f, 0.f, H - 60.f), FLinearColor(0.95f, 0.97f, 1.f), 8000.f, 1800.f, false);

	// Gach dan duong cho nguoi khiem thi
	Deco(FVector(500.f, 0.f, 0.6f), FVector(800.f, 30.f, 1.2f), S(240, 200, 30), Black, 0.8f);
	Deco(FVector(L - 300.f, 0.f, 0.6f), FVector(30.f, W - 200.f, 1.2f), S(240, 200, 30), Black, 0.8f);

	// May ban ve doc tuong phai
	const float MY = W * 0.5f - 40.f;
	for (int32 i = 0; i < 4; ++i)
	{
		const float X = 280.f + i * 110.f;
		UStaticMeshComponent* M = Box(FVector(X, MY, 85.f), FVector(90.f, 60.f, 170.f), S(210, 215, 222), 0.35f, 0.4f);
		Deco(FVector(X, MY - 31.f, 110.f), FVector(50.f, 2.f, 36.f), S(20, 40, 60), FLinearColor(0.4f, 1.f, 1.6f));
		Deco(FVector(X, MY - 33.f, 150.f), FVector(70.f, 4.f, 14.f), S(20, 120, 60), FLinearColor(0.1f, 0.6f, 0.3f));
		Use(M, ETokyoUseKind::Ticket, 0, TEXT("Máy bán vé / thẻ IC"));
	}
	UStaticMeshComponent* Fare = Box(FVector(500.f, W * 0.5f - 6.f, 260.f), FVector(460.f, 8.f, 140.f), S(240, 240, 240), 0.5f, 0.f,
		FLinearColor(1.2f, 1.2f, 1.2f));
	for (int32 i = 0; i < 12; ++i)
	{
		Deco(FVector(300.f + i * 36.f, W * 0.5f - 11.f, 220.f + (i % 4) * 25.f), FVector(28.f, 1.f, 6.f),
			GoodsPalette[(i * 5) % NumGoodsColors], GoodsPalette[(i * 5) % NumGoodsColors]);
	}
	Use(Fare, ETokyoUseKind::Look, 0, TEXT("Bảng giá vé"),
		TEXT("Tìm ga cần đến trên bản đồ, con số bên cạnh là giá vé. Có thẻ IC thì chỉ cần chạm ở cổng."));

	// Day cong soat ve
	const float GX = 950.f;
	const int32 Gates = 7;
	for (int32 i = 0; i < Gates; ++i)
	{
		const float Y = -W * 0.5f + 160.f + i * ((W - 320.f) / (Gates - 1));
		UStaticMeshComponent* G = Box(FVector(GX, Y, 52.f), FVector(160.f, 22.f, 104.f), S(205, 208, 212), 0.3f, 0.3f);
		Deco(FVector(GX - 50.f, Y, 105.f), FVector(30.f, 20.f, 2.f), S(30, 60, 120), FLinearColor(0.3f, 0.7f, 2.f));
		Deco(FVector(GX - 82.f, Y, 90.f), FVector(2.f, 16.f, 10.f), S(20, 20, 20), FLinearColor(0.2f, 1.6f, 0.4f));
		Use(G, ETokyoUseKind::Gate, 0, TEXT("Chạm thẻ IC qua cổng"));
	}
	// Vach chan hai dau day cong (khe toi cong ngoai cung qua hep de lach qua)
	Box(FVector(GX, -W * 0.5f + 74.5f, 55.f), FVector(160.f, 149.f, 110.f), S(225, 226, 228), 0.5f);
	Box(FVector(GX, W * 0.5f - 74.5f, 55.f), FVector(160.f, 149.f, 110.f), S(225, 226, 228), 0.5f);

	// Ke ga va doan tau dung yen
	Box(FVector(L - 130.f, 0.f, 10.f), FVector(20.f, W, 20.f), S(240, 200, 30), 0.8f);
	const FLinearColor Body = S(200, 205, 210);
	UStaticMeshComponent* Train = Box(FVector(L - 60.f, 0.f, 160.f), FVector(110.f, W - 40.f, 300.f), Body, 0.25f, 0.7f);
	Deco(FVector(L - 116.f, 0.f, 120.f), FVector(2.f, W - 40.f, 14.f), S(40, 160, 70));
	for (int32 i = 0; i < 6; ++i)
	{
		Deco(FVector(L - 117.f, -W * 0.5f + 120.f + i * ((W - 240.f) / 5.f), 200.f), FVector(2.f, 110.f, 80.f),
			S(40, 50, 60), FLinearColor(1.f, 1.f, 0.9f) * 0.8f);
	}
	Use(Train, ETokyoUseKind::Look, 0, TEXT("Tàu điện"),
		TEXT("Tàu ở Tokyo đến đúng giờ từng phút. Xếp hàng theo vạch trên sân ga, để người xuống trước rồi mới lên."));
	UStaticMeshComponent* Departure = Box(FVector(GX + 120.f, 0.f, H - 90.f), FVector(10.f, 360.f, 70.f), S(15, 15, 18), 0.4f);
	Label(FVector(GX + 114.f, 0.f, H - 75.f), 180.f, TEXT("SHIBUYA"), 20.f, FColor(255, 170, 40));
	Label(FVector(GX + 114.f, 0.f, H - 105.f), 180.f, FString::Printf(TEXT("LOCAL  %02d:%02d"), 6 + (Door.Seed % 17), (Door.Seed * 7) % 60),
		14.f, FColor(120, 255, 140));
	Use(Departure, ETokyoUseKind::Look, 0, TEXT("Bảng giờ tàu"),
		TEXT("Bảng điện tử ghi giờ, loại tàu (thường, nhanh) và ga cuối. Tàu cuối thường khoảng 0 giờ đêm."));
	(void)R;
}

void ATokyoInterior::BuildOffice(FRandomStream& R, bool bLobby)
{
	if (bLobby)
	{
		Shell(S(210, 205, 196), S(190, 160, 120), S(235, 235, 235));
		Box(FVector(L * 0.5f, 0.f, 0.5f), FVector(L - 100.f, W - 100.f, 1.f), S(225, 222, 215), 0.12f);
		UStaticMeshComponent* Desk = Box(FVector(650.f, 0.f, 55.f), FVector(80.f, 320.f, 110.f), S(245, 245, 245), 0.2f);
		Deco(FVector(650.f, 0.f, 112.f), FVector(90.f, 330.f, 4.f), S(60, 60, 64));
		Chair(FVector(720.f, -60.f, 0.f), 180.f, S(40, 40, 44));
		Deco(FVector(L - 4.f, 0.f, 230.f), FVector(4.f, 300.f, 120.f), S(30, 30, 34), FLinearColor(0.2f, 0.4f, 0.9f));
		Ball(FVector(L - 8.f, 0.f, 230.f), FVector(4.f, 80.f, 80.f), FLinearColor::White, FLinearColor(2.f, 2.f, 2.2f));
		Use(Desk, ETokyoUseKind::Look, 0, TEXT("Quầy lễ tân"),
			TEXT("Lễ tân cúi chào: \"Irasshaimase!\" Văn phòng ở các tầng trên — hãy đi thang máy."));
		Box(FVector(300.f, W * 0.5f - 60.f, 22.f), FVector(240.f, 80.f, 44.f), S(60, 70, 90), 0.8f);
		Box(FVector(300.f, W * 0.5f - 15.f, 60.f), FVector(240.f, 14.f, 80.f), S(60, 70, 90), 0.8f);
		for (int32 i = 0; i < 3; ++i)
		{
			UStaticMeshComponent* Pot = Prop(CylinderMesh, FVector(250.f + i * 300.f, -W * 0.5f + 60.f, 26.f), FVector(44.f, 44.f, 50.f),
				S(60, 60, 64), 10.f);
			AttachBit(this, Pot, SphereMesh, FVector(0.f, 0.f, 80.f), FVector(80.f, 80.f, 130.f), Mat(S(40, 105, 50), 0.8f, 0.f, Black));
		}
		for (int32 i = 0; i < 3; ++i)
		{
			Deco(FVector(250.f + i * 350.f, 0.f, H - 3.f), FVector(250.f, 250.f, 4.f), FLinearColor::White, FLinearColor(4.f, 4.f, 4.f));
		}
		Lamp(FVector(L * 0.4f, 0.f, H - 60.f), FLinearColor(1.f, 0.96f, 0.9f), 6000.f, 1500.f, true);
		Lamp(FVector(L * 0.8f, 0.f, H - 60.f), FLinearColor(1.f, 0.96f, 0.9f), 4000.f, 1200.f, false);
		return;
	}

	Shell(S(80, 90, 105), S(238, 238, 236), S(245, 245, 245));
	for (int32 i = 0; i < 4; ++i)
	{
		Window(300.f + i * 300.f, true, 220.f, 90.f, 160.f);
		Window(300.f + i * 300.f, false, 220.f, 90.f, 160.f);
	}
	for (int32 i = 0; i < 4; ++i)
	{
		for (int32 Side = -1; Side <= 1; Side += 2)
		{
			Deco(FVector(250.f + i * 300.f, Side * 220.f, H - 3.f), FVector(180.f, 40.f, 4.f), FLinearColor::White,
				FLinearColor(5.f, 5.f, 5.2f) * (Night > 0.6f ? 0.6f : 1.f));
		}
	}
	Lamp(FVector(L * 0.3f, 0.f, H - 40.f), FLinearColor(0.96f, 0.98f, 1.f), 5000.f, 1400.f, true);
	Lamp(FVector(L * 0.7f, 0.f, H - 40.f), FLinearColor(0.96f, 0.98f, 1.f), 5000.f, 1400.f, false);

	// Cum ban lam viec
	const FLinearColor DeskCol = S(235, 235, 232);
	for (int32 Col = 0; Col < 3; ++Col)
	{
		for (int32 Row = 0; Row < 2; ++Row)
		{
			const float X = 330.f + Col * 280.f;
			const float Y = Row == 0 ? -220.f : 220.f;
			Box(FVector(X, Y, 72.f), FVector(240.f, 150.f, 4.f), DeskCol, 0.4f);
			Deco(FVector(X, Y, 50.f), FVector(4.f, 150.f, 40.f), S(160, 160, 165));
			for (int32 Seat = 0; Seat < 4; ++Seat)
			{
				const float SX = X + ((Seat & 1) ? 60.f : -60.f);
				const float Facing = (Seat & 2) ? 1.f : -1.f;
				const FVector Mon(SX, Y - Facing * 15.f, 100.f);
				Deco(Mon, FVector(50.f, 3.f, 32.f), S(20, 20, 24), FLinearColor(0.4f, 0.6f, 1.f) * R.FRandRange(0.4f, 1.2f));
				Deco(FVector(SX, Y - Facing * 15.f, 78.f), FVector(10.f, 10.f, 10.f), S(40, 40, 44));
				Deco(FVector(SX, Y + Facing * 15.f, 75.f), FVector(40.f, 14.f, 2.f), S(50, 50, 54));
				if (R.FRand() < 0.5f)
				{
					Goods(FVector(SX + 30.f, Y + Facing * 30.f, 79.f), FVector(20.f, 28.f, 6.f), 9);
				}
				Chair(FVector(SX, Y + Facing * 105.f, 0.f), Facing > 0.f ? -90.f : 90.f, S(40, 40, 46));
			}
		}
	}
	// Ban hop, bang trang, may loc nuoc
	TableWithChairs(R, FVector(L - 220.f, 0.f, 0.f), false, S(180, 140, 100), 4);
	UStaticMeshComponent* Board = Box(FVector(L - 4.f, 0.f, 160.f), FVector(4.f, 260.f, 110.f), FLinearColor::White, 0.2f);
	for (int32 i = 0; i < 5; ++i)
	{
		Deco(FVector(L - 7.f, R.FRandRange(-100.f, 100.f), R.FRandRange(120.f, 200.f)), FVector(1.f, R.FRandRange(40.f, 100.f), 3.f),
			i % 2 ? S(30, 60, 160) : S(180, 30, 30));
	}
	Use(Board, ETokyoUseKind::Look, 0, TEXT("Bảng trắng"),
		TEXT("Kế hoạch tuần: \"họp sáng 9:00\", \"nộp báo cáo\"... Dân văn phòng Tokyo rất đúng giờ."));
	UStaticMeshComponent* Water = Box(FVector(L - 40.f, W * 0.5f - 40.f, 60.f), FVector(40.f, 40.f, 120.f), S(230, 230, 230));
	Cyl(FVector(L - 40.f, W * 0.5f - 40.f, 140.f), 30.f, 40.f, S(150, 200, 240), 0.05f);
	Use(Water, ETokyoUseKind::Look, 0, TEXT("Máy nước"), TEXT("Nước lạnh miễn phí. Bạn uống một cốc và thấy tỉnh táo hơn."));
	for (int32 i = 0; i < 4; ++i)
	{
		Prop(CubeMesh, FVector(L - 380.f + i * 50.f, -W * 0.5f + 40.f, 16.f), FVector(40.f, 30.f, 30.f), S(190, 150, 100), 2.f);
	}
}

void ATokyoInterior::BuildHome(FRandomStream& R)
{
	const FLinearColor Tatami = S(196, 190, 130);
	const FLinearColor Wood = S(165, 125, 85);
	Shell(S(140, 138, 132), S(236, 228, 210), S(220, 205, 175));

	// Genkan: san da thap o loi vao, phan con lai la san go/tatami cao 15 cm
	const float G = 130.f;
	Box(FVector(G + (L - G) * 0.5f, 0.f, 7.5f), FVector(L - G, W, 15.f), Wood, 0.5f);
	Box(FVector((G + L) * 0.5f, 0.f, 15.5f), FVector(L - G - 120.f, W - 120.f, 1.f), Tatami, 0.9f);
	for (int32 i = 0; i < 4; ++i)
	{
		Deco(FVector(G + 60.f + i * ((L - G - 120.f) / 3.f), 0.f, 16.2f), FVector(3.f, W - 120.f, 0.6f), S(40, 60, 45));
	}
	Deco(FVector((G + L) * 0.5f, 0.f, 16.2f), FVector(L - G - 120.f, 3.f, 0.6f), S(40, 60, 45));
	Box(FVector(50.f, W * 0.5f - 40.f, 50.f), FVector(80.f, 60.f, 100.f), Wood * 0.8f, 0.5f);
	Deco(FVector(80.f, 70.f, 2.f), FVector(28.f, 12.f, 4.f), S(80, 110, 160));
	Deco(FVector(80.f, 90.f, 2.f), FVector(28.f, 12.f, 4.f), S(80, 110, 160));

	// Ban tron thap (chabudai) va dem ngoi
	const FVector T(L * 0.55f, 40.f, 15.f);
	Cyl(T + FVector(0.f, 0.f, 33.f), 100.f, 4.f, Wood * 0.9f, 0.4f);
	Cyl(T + FVector(0.f, 0.f, 16.f), 70.f, 30.f, Wood * 0.6f, 0.6f);
	Cyl(T + FVector(-15.f, 10.f, 39.f), 10.f, 8.f, S(240, 240, 240), 0.2f);
	Cyl(T + FVector(20.f, -10.f, 41.f), 14.f, 12.f, S(110, 140, 90), 0.4f);
	for (int32 i = 0; i < 4; ++i)
	{
		const FVector Dir = FRotator(0.f, i * 90.f + 45.f, 0.f).Vector();
		Prop(CubeMesh, T + Dir * 85.f + FVector(0.f, 0.f, 6.f), FVector(50.f, 50.f, 8.f), i % 2 ? S(160, 50, 60) : S(60, 80, 140), 1.f);
	}

	// Futon de ngu
	const FVector F(L - 140.f, -W * 0.5f + 110.f, 15.f);
	UStaticMeshComponent* Bed = Box(F + FVector(0.f, 0.f, 6.f), FVector(200.f, 100.f, 12.f), S(245, 245, 240), 0.9f);
	Deco(F + FVector(-20.f, 0.f, 14.f), FVector(150.f, 104.f, 6.f), (Door.Seed % 2) ? S(90, 120, 180) : S(200, 120, 130));
	Deco(F + FVector(80.f, 0.f, 16.f), FVector(30.f, 60.f, 10.f), FLinearColor::White);
	Use(Bed, ETokyoUseKind::Bed, 0, TEXT("Ngủ một giấc (đến 7 giờ sáng)"));

	// TV, bep nho, tu lanh
	UStaticMeshComponent* TV = Box(FVector(L * 0.71f, W * 0.5f - 30.f, 78.f), FVector(110.f, 8.f, 65.f), S(20, 20, 22), 0.2f, 0.f,
		FLinearColor(0.5f, 0.7f, 1.f) * 0.8f);
	Box(FVector(L * 0.71f, W * 0.5f - 30.f, 30.f), FVector(150.f, 40.f, 30.f), Wood * 0.7f, 0.5f);
	Use(TV, ETokyoUseKind::Look, 0, TEXT("Ti vi"),
		TEXT("TV đang chiếu dự báo thời tiết Tokyo và một chương trình nấu ăn rất ồn ào."));
	Box(FVector(320.f, W * 0.5f - 35.f, 60.f), FVector(240.f, 60.f, 90.f), S(230, 230, 228), 0.4f);
	Deco(FVector(300.f, W * 0.5f - 35.f, 106.f), FVector(50.f, 40.f, 2.f), S(180, 182, 186));
	UStaticMeshComponent* Fridge = Box(FVector(470.f, W * 0.5f - 40.f, 95.f), FVector(60.f, 60.f, 160.f), S(240, 240, 240), 0.3f);
	Use(Fridge, ETokyoUseKind::Look, 0, TEXT("Tủ lạnh"), TEXT("Trong tủ có trà lúa mạch lạnh và vài hộp natto."));
	Prop(CylinderMesh, FVector(240.f, W * 0.5f - 35.f, 118.f), FVector(16.f, 16.f, 20.f), S(200, 60, 40), 1.f);

	// Cua so shoji va den tron
	Window(L - 300.f, true, 220.f, 90.f, 120.f);
	for (int32 i = 0; i < 5; ++i)
	{
		Deco(FVector(L - 300.f - 110.f + i * 55.f, -W * 0.5f + 5.f, 150.f), FVector(2.f, 2.f, 120.f), S(200, 180, 140));
	}
	Ball(FVector(L * 0.55f, 0.f, H - 15.f), FVector(60.f, 60.f, 18.f), FLinearColor::White, FLinearColor(4.f, 3.6f, 3.f));
	Lamp(FVector(L * 0.55f, 0.f, H - 40.f), FLinearColor(1.f, 0.88f, 0.72f), 2500.f, 900.f, true);
	if (R.FRand() < 0.6f)
	{
		UStaticMeshComponent* Pot = Prop(CylinderMesh, FVector(L - 40.f, W * 0.5f - 40.f, 36.f), FVector(30.f, 30.f, 40.f), S(180, 90, 60), 5.f);
		AttachBit(this, Pot, SphereMesh, FVector(0.f, 0.f, 45.f), FVector(50.f, 50.f, 60.f), Mat(S(60, 120, 50), 0.8f, 0.f, Black));
	}
}
