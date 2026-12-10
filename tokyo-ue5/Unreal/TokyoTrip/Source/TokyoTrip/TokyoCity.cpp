#include "TokyoCity.h"
#include "TokyoTrip.h"
#include "TokyoPlayerController.h"
#include "TravelComponent.h"
#include "TokyoDayNight.h"
#include "TokyoCar.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/BoxComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Engine/StaticMesh.h"
#include "Engine/CollisionProfile.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "UObject/ConstructorHelpers.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "EngineUtils.h"

namespace
{
	struct FPlaceStyle
	{
		FLinearColor Sign;
		FLinearColor Glow;
		bool bSign;
	};

	FPlaceStyle StyleFor(ETokyoPlace Place)
	{
		switch (Place)
		{
		case ETokyoPlace::Konbini:    return { FLinearColor(0.08f, 0.42f, 0.85f), FLinearColor(1.f, 1.f, 1.f) * 3.f, true };
		case ETokyoPlace::Restaurant: return { FLinearColor(0.75f, 0.12f, 0.08f), FLinearColor(1.f, 0.7f, 0.4f) * 2.f, true };
		case ETokyoPlace::Cafe:       return { FLinearColor(0.35f, 0.22f, 0.12f), FLinearColor(1.f, 0.75f, 0.5f) * 1.8f, true };
		case ETokyoPlace::Izakaya:    return { FLinearColor(0.62f, 0.08f, 0.05f), FLinearColor(1.f, 0.55f, 0.3f) * 2.f, true };
		case ETokyoPlace::Karaoke:    return { FLinearColor(0.55f, 0.15f, 0.75f), FLinearColor(0.9f, 0.5f, 1.f) * 2.5f, true };
		case ETokyoPlace::Shop:       return { FLinearColor(0.95f, 0.72f, 0.1f), FLinearColor(1.f, 0.9f, 0.7f) * 2.2f, true };
		case ETokyoPlace::Bank:       return { FLinearColor(0.1f, 0.2f, 0.45f), FLinearColor(0.8f, 0.9f, 1.f) * 1.2f, true };
		case ETokyoPlace::Shrine:     return { FLinearColor(0.8f, 0.15f, 0.05f), FLinearColor::Black, false };
		case ETokyoPlace::Station:    return { FLinearColor(0.1f, 0.55f, 0.25f), FLinearColor(0.9f, 1.f, 0.9f) * 2.5f, true };
		case ETokyoPlace::Office:     return { FLinearColor::White, FLinearColor(0.8f, 0.9f, 1.f) * 1.f, false };
		default:                      return { FLinearColor::White, FLinearColor(1.f, 0.8f, 0.55f) * 0.6f, false };
		}
	}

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
					Row.Add(N->AsNumber());
				}
			}
		}
		return Out;
	}

	TWeakObjectPtr<ATokyoCity> GCity;

	const FLinearColor Vermilion(0.78f, 0.13f, 0.04f);

	/** Doi sac do (do) va do sang (HSV) - mau thu hai cho mat bien pha mau. */
	FLinearColor ShiftHue(const FLinearColor& C, float Deg, float Light)
	{
		FLinearColor HSV = C.LinearRGBToHSV();
		HSV.R = FMath::Fmod(HSV.R + Deg + 360.f, 360.f);
		HSV.B = FMath::Min(HSV.B * Light, 1.f);
		return HSV.HSVToLinearRGB();
	}

	// Kieu be mat cua M_TokyoProp (tham so Kind)
	constexpr float KPaint = 0.f, KPlastic = 1.f, KMetal = 2.f, KWood = 3.f, KStone = 4.f, KBronze = 5.f, KGlow = 6.f, KPaper = 7.f;
}

ATokyoCity::ATokyoCity()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.f;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));
	CubeMesh = CubeFinder.Object;
	CylinderMesh = CylFinder.Object;
	SphereMesh = SphereFinder.Object;
	ConeMesh = ConeFinder.Object;

	PaintMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Tokyo/Materials/M_TokyoPaint.M_TokyoPaint")));
	CarPaintMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Tokyo/Materials/M_TokyoCarPaint.M_TokyoCarPaint")));
	PropMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Tokyo/Materials/M_TokyoProp.M_TokyoProp")));
}

ATokyoCity* ATokyoCity::Get(const UObject* WorldContext)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World)
	{
		return nullptr;
	}
	if (GCity.IsValid() && GCity->GetWorld() == World)
	{
		return GCity.Get();
	}
	for (TActorIterator<ATokyoCity> It(World); It; ++It)
	{
		GCity = *It;
		return *It;
	}
	return nullptr;
}

// ------------------------------------------------------------------ vat lieu

UMaterialInterface* ATokyoCity::GetPaint(const UObject* WorldContext, const FLinearColor& Color, float Roughness,
	float Metallic, const FLinearColor& Glow, float GlowAtNight)
{
	if (ATokyoCity* City = Get(WorldContext))
	{
		return City->Paint(Color, Roughness, Metallic, Glow, GlowAtNight);
	}
	return nullptr;
}

UMaterialInterface* ATokyoCity::Paint(const FLinearColor& Color, float Roughness, float Metallic,
	const FLinearColor& Glow, float GlowAtNight)
{
	uint32 Key = GetTypeHash(Color);
	Key = HashCombine(Key, GetTypeHash(Roughness));
	Key = HashCombine(Key, GetTypeHash(Metallic));
	Key = HashCombine(Key, GetTypeHash(Glow));
	Key = HashCombine(Key, GetTypeHash(GlowAtNight));
	if (TObjectPtr<UMaterialInstanceDynamic>* Found = PaintCache.Find(Key))
	{
		return Found->Get();
	}
	if (!PaintBase)
	{
		PaintBase = PaintMaterial.LoadSynchronous();
		if (!PaintBase)
		{
			UE_LOG(LogTokyo, Warning, TEXT("Chua co M_TokyoPaint (chay tokyo_import.py). Dung vat lieu mac dinh."));
			PaintBase = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
		}
	}
	UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(PaintBase, this);
	if (!MID)
	{
		return PaintBase;
	}
	MID->SetVectorParameterValue(TEXT("Color"), Color);
	MID->SetScalarParameterValue(TEXT("Roughness"), Roughness);
	MID->SetScalarParameterValue(TEXT("Metallic"), Metallic);
	MID->SetVectorParameterValue(TEXT("Glow"), Glow);
	MID->SetScalarParameterValue(TEXT("GlowAtNight"), GlowAtNight);
	PaintCache.Add(Key, MID);
	return MID;
}

UMaterialInterface* ATokyoCity::PropPaint(const FLinearColor& Color, const FLinearColor& Color2, float Roughness, float Metallic,
	float Kind, const FLinearColor& Glow, float GlowAtNight)
{
	if (!PropBase)
	{
		PropBase = PropMaterial.IsNull() ? nullptr : PropMaterial.LoadSynchronous();
		if (!PropBase)
		{
			return Paint(Color, Roughness, Metallic, Glow, GlowAtNight);
		}
	}
	uint32 Key = HashCombine(GetTypeHash(Color), GetTypeHash(Color2));
	Key = HashCombine(Key, GetTypeHash(Roughness));
	Key = HashCombine(Key, GetTypeHash(Metallic));
	Key = HashCombine(Key, GetTypeHash(Kind));
	Key = HashCombine(Key, GetTypeHash(Glow));
	Key = HashCombine(Key, GetTypeHash(GlowAtNight));
	if (TObjectPtr<UMaterialInstanceDynamic>* Found = PropCache.Find(Key))
	{
		return Found->Get();
	}
	UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(PropBase, this);
	if (!MID)
	{
		return PropBase;
	}
	MID->SetVectorParameterValue(TEXT("Color"), Color);
	MID->SetVectorParameterValue(TEXT("Color2"), Color2);
	MID->SetScalarParameterValue(TEXT("Roughness"), Roughness);
	MID->SetScalarParameterValue(TEXT("Metallic"), Metallic);
	MID->SetScalarParameterValue(TEXT("Kind"), Kind);
	MID->SetVectorParameterValue(TEXT("Glow"), Glow);
	MID->SetScalarParameterValue(TEXT("GlowAtNight"), GlowAtNight);
	PropCache.Add(Key, MID);
	return MID;
}

UStaticMesh* ATokyoCity::RoundMesh(const TSoftObjectPtr<UStaticMesh>& Mesh) const
{
	return (bUseRoundProps && !Mesh.IsNull()) ? Mesh.LoadSynchronous() : nullptr;
}

UInstancedStaticMeshComponent* ATokyoCity::MakeVisual(UStaticMesh* Mesh, const TMap<FString, UMaterialInterface*>& SlotMaterials,
	float CullDistance, bool bShadow)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
	C->SetupAttachment(RootComponent);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCastShadow(bShadow);
	C->SetCullDistances(0, FMath::RoundToInt(CullDistance));
	// Doi xung truc nhap glb dat o component (giong TokyoStreetDressing) de moi instance co dinh thuc duong
	C->SetRelativeScale3D(FVector(1.f, MeshMirrorY < 0.f ? -1.f : 1.f, 1.f));
	TArray<FString> Keys;
	SlotMaterials.GetKeys(Keys);
	Keys.Sort([](const FString& A, const FString& B) { return A.Len() > B.Len(); });
	const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		const FString Name = Slots[i].MaterialSlotName.ToString();
		const FString* Hit = Keys.FindByPredicate([&Name](const FString& K) { return Name.Equals(K, ESearchCase::IgnoreCase); });
		if (!Hit)
		{
			Hit = Keys.FindByPredicate([&Name](const FString& K) { return Name.Contains(K, ESearchCase::IgnoreCase); });
		}
		if (Hit && SlotMaterials[*Hit])
		{
			C->SetMaterial(i, SlotMaterials[*Hit]);
		}
	}
	C->RegisterComponent();
	AddInstanceComponent(C);
	ISMs.Add(C);
	return C;
}

FTransform ATokyoCity::PropXf(const FVector& Base, float Yaw, const FVector& Offset, float Roll) const
{
	// dinh mesh * Scale(s, s*doixung, s) * Quay(MeshYaw) * Quay(yaw, nghieng) * dat vi tri; component da mang doi xung
	const float Mirror = MeshMirrorY < 0.f ? -1.f : 1.f;
	const FRotator Rot(0.f, Yaw, 0.f);
	const FMatrix Desired =
		FScaleMatrix(FVector(MeshScale, MeshScale * Mirror, MeshScale)) *
		FRotationMatrix(FRotator(0.f, MeshYaw, 0.f)) *
		FRotationMatrix(FRotator(0.f, Yaw, Roll)) *
		FTranslationMatrix(Base + Rot.RotateVector(Offset));
	return FTransform(Desired * FScaleMatrix(FVector(1.f, Mirror, 1.f)));
}

void ATokyoCity::HideOld(UPrimitiveComponent* C)
{
	if (C)
	{
		// chi an hinh: va cham va tia Visibility (bam E) giu nguyen
		C->bAffectDistanceFieldLighting = false;
		C->SetCastShadow(false);
		C->SetHiddenInGame(true);
	}
}

// ------------------------------------------------------------------ tai du lieu

bool ATokyoCity::LoadWorld()
{
	const FString Path = FPaths::ProjectContentDir() / WorldFile;
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		UE_LOG(LogTokyo, Error, TEXT("Khong doc duoc %s"), *Path);
		return false;
	}
	TSharedPtr<FJsonObject> Json;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Json) || !Json.IsValid())
	{
		UE_LOG(LogTokyo, Error, TEXT("File the gioi hong: %s"), *Path);
		return false;
	}

	for (const TArray<double>& R : ReadRows(Json, TEXT("doors")))
	{
		if (R.Num() < 8)
		{
			continue;
		}
		FTokyoDoor D;
		D.Location = FVector(R[0], R[1], R[2]);
		D.Yaw = static_cast<float>(R[3]);
		D.Place = static_cast<ETokyoPlace>(FMath::Clamp(static_cast<int32>(R[4]), 0, static_cast<int32>(ETokyoPlace::Home)));
		D.Floors = FMath::Max(1, static_cast<int32>(R[5]));
		D.Seed = static_cast<int32>(R[6]);
		D.Sub = static_cast<int32>(R[7]);
		// Cot 9 (tuy chon): kieu cua. 1 = cua hang Center Gai: khung, kinh, bien da dung trong o ban do (Tools/center_gai_shops.py)
		D.Style = R.Num() > 8 ? static_cast<int32>(R[8]) : 0;
		Doors.Add(D);
	}
	// Via he cao hon mat duong (build_tiles.py ghi "sidewalk_cm"); do dat tren via he dung tren mat do.
	double SidewalkCm = 0.0;
	Json->TryGetNumberField(TEXT("sidewalk_cm"), SidewalkCm);
	auto ReadSpots = [&Json, SidewalkCm](const TCHAR* Field, TArray<FTokyoSpot>& Out)
	{
		for (const TArray<double>& R : ReadRows(Json, Field))
		{
			if (R.Num() < 3)
			{
				continue;
			}
			FTokyoSpot S;
			S.Location = FVector(R[0], R[1], SidewalkCm);
			S.Yaw = static_cast<float>(R[2]);
			S.Variant = R.Num() > 3 ? static_cast<int32>(R[3]) : 0;
			// Cot 5 (tuy chon) = do cao mat dat (cm), vd. ban dong dau tren mat pho Center Gai (bang mat duong)
			if (R.Num() > 4)
			{
				S.Location.Z = R[4];
			}
			Out.Add(S);
		}
	};
	ReadSpots(TEXT("lamps"), LampSpots);
	for (const FTokyoSpot& S : LampSpots)
	{
		// Kieu 1 = cot den pho Center Gai (hinh hoc nam trong o ban do, 4 bong cau quanh dinh cot ~6.6 m)
		LampHeads.Add(S.Variant == 1 ? S.Location + FVector(0.f, 0.f, 640.f)
			: S.Location + FRotator(0.f, S.Yaw, 0.f).Vector() * 110.f + FVector(0.f, 0.f, 570.f));
	}
	ReadSpots(TEXT("vending"), Vending);
	ReadSpots(TEXT("postboxes"), PostBoxes);
	ReadSpots(TEXT("parking"), Parking);
	ReadSpots(TEXT("stamps"), Stamps);
	// Poster giay dan tuong: [X, Y, Z, yaw, o atlas 0..7, nghieng (do)]
	for (const TArray<double>& R : ReadRows(Json, TEXT("posters")))
	{
		if (R.Num() < 4)
		{
			continue;
		}
		FTokyoSpot S;
		S.Location = FVector(R[0], R[1], R[2]);
		S.Yaw = static_cast<float>(R[3]);
		S.Variant = R.Num() > 4 ? static_cast<int32>(R[4]) : -1;
		Posters.Add(S);
		PosterRoll.Add(R.Num() > 5 ? static_cast<float>(R[5]) : 0.f);
	}

	// Diem xem thong tin: {"p": [X, Y, Z], "yaw": do, "box": [day, rong, cao], "name": "...", "text": "..."}
	const TArray<TSharedPtr<FJsonValue>>* InfoArr = nullptr;
	if (Json->TryGetArrayField(TEXT("infos"), InfoArr) && InfoArr)
	{
		for (const TSharedPtr<FJsonValue>& V : *InfoArr)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			if (!V.IsValid() || !V->TryGetObject(Obj) || !Obj || !Obj->IsValid())
			{
				continue;
			}
			const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
			const TArray<TSharedPtr<FJsonValue>>* B = nullptr;
			if (!(*Obj)->TryGetArrayField(TEXT("p"), P) || !P || P->Num() < 3)
			{
				continue;
			}
			FTokyoInfo I;
			I.Location = FVector((*P)[0]->AsNumber(), (*P)[1]->AsNumber(), (*P)[2]->AsNumber());
			double Yaw = 0.0;
			(*Obj)->TryGetNumberField(TEXT("yaw"), Yaw);
			I.Yaw = static_cast<float>(Yaw);
			if ((*Obj)->TryGetArrayField(TEXT("box"), B) && B && B->Num() >= 3)
			{
				I.Box = FVector((*B)[0]->AsNumber(), (*B)[1]->AsNumber(), (*B)[2]->AsNumber());
			}
			(*Obj)->TryGetStringField(TEXT("name"), I.Name);
			(*Obj)->TryGetStringField(TEXT("text"), I.Text);
			if (!I.Text.IsEmpty())
			{
				Infos.Add(I);
			}
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* SpawnArr = nullptr;
	if (Json->TryGetArrayField(TEXT("spawn"), SpawnArr) && SpawnArr && SpawnArr->Num() >= 4)
	{
		Spawn = FVector((*SpawnArr)[0]->AsNumber(), (*SpawnArr)[1]->AsNumber(), (*SpawnArr)[2]->AsNumber());
		SpawnYaw = static_cast<float>((*SpawnArr)[3]->AsNumber());
	}
	const TArray<TSharedPtr<FJsonValue>>* CarArr = nullptr;
	if (Json->TryGetArrayField(TEXT("car_spawn"), CarArr) && CarArr && CarArr->Num() >= 3)
	{
		CarSpawn = FVector((*CarArr)[0]->AsNumber(), (*CarArr)[1]->AsNumber(), 0.f);
		CarSpawnYaw = static_cast<float>((*CarArr)[2]->AsNumber());
		bHasCarSpawn = true;
	}
	const TArray<TSharedPtr<FJsonValue>>* ScrArr = nullptr;
	if (Json->TryGetArrayField(TEXT("scramble"), ScrArr) && ScrArr && ScrArr->Num() >= 2)
	{
		ScrambleCenter = FVector((*ScrArr)[0]->AsNumber(), (*ScrArr)[1]->AsNumber(), 0.f);
	}

	const TArray<TSharedPtr<FJsonValue>>* BoundsArr = nullptr;
	if (Json->TryGetArrayField(TEXT("bounds"), BoundsArr) && BoundsArr && BoundsArr->Num() >= 4)
	{
		PlayBounds = FBox2D(FVector2D((*BoundsArr)[0]->AsNumber(), (*BoundsArr)[1]->AsNumber()),
			FVector2D((*BoundsArr)[2]->AsNumber(), (*BoundsArr)[3]->AsNumber()));
	}

	UE_LOG(LogTokyo, Log, TEXT("Shibuya: %d cua, %d den duong, %d may ban nuoc, %d hom thu, %d cho dau xe, %d diem dong dau"),
		Doors.Num(), LampSpots.Num(), Vending.Num(), PostBoxes.Num(), Parking.Num(), Stamps.Num());
	return true;
}

// ------------------------------------------------------------------ dung canh

UInstancedStaticMeshComponent* ATokyoCity::MakeISM(UStaticMesh* Mesh, UMaterialInterface* Material, ETokyoUseKind Kind, bool bCollide)
{
	UInstancedStaticMeshComponent* ISM = NewObject<UInstancedStaticMeshComponent>(this);
	ISM->SetupAttachment(RootComponent);
	ISM->SetStaticMesh(Mesh);
	if (Material)
	{
		ISM->SetMaterial(0, Material);
	}
	if (bCollide)
	{
		ISM->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	}
	else
	{
		ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	ISM->RegisterComponent();
	AddInstanceComponent(ISM);
	ISMs.Add(ISM);
	FISMInfo Info;
	Info.Kind = Kind;
	ISMInfo.Add(ISM, Info);
	return ISM;
}

void ATokyoCity::Place(UInstancedStaticMeshComponent* ISM, const FVector& Base, float Yaw, const FVector& Offset,
	const FVector& SizeCm, int32 Entry)
{
	const FRotator Rot(0.f, Yaw, 0.f);
	const FTransform T(Rot, Base + Rot.RotateVector(Offset), SizeCm / 100.f);
	ISM->AddInstance(T, true);
	if (FISMInfo* Info = ISMInfo.Find(ISM))
	{
		Info->Entries.Add(Entry);
	}
}

UStaticMeshComponent* ATokyoCity::AddPart(UStaticMesh* Mesh, const FVector& Base, float Yaw, const FVector& Offset,
	const FVector& SizeCm, UMaterialInterface* Material, const FRotator& ExtraRot)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetupAttachment(RootComponent);
	C->SetStaticMesh(Mesh);
	const FRotator Rot(0.f, Yaw, 0.f);
	C->SetWorldTransform(FTransform(Rot + ExtraRot, Base + Rot.RotateVector(Offset), SizeCm / 100.f));
	if (Material)
	{
		C->SetMaterial(0, Material);
	}
	C->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	C->RegisterComponent();
	AddInstanceComponent(C);
	return C;
}

void ATokyoCity::BuildDoors()
{
	const UEnum* PlaceEnum = StaticEnum<ETokyoPlace>();
	const int32 NumPlaces = PlaceEnum ? PlaceEnum->NumEnums() - 1 : 11;
	TArray<UInstancedStaticMeshComponent*> DoorISM;
	TArray<UInstancedStaticMeshComponent*> SignISM;
	for (int32 P = 0; P < NumPlaces; ++P)
	{
		const FPlaceStyle S = StyleFor(static_cast<ETokyoPlace>(P));
		DoorISM.Add(MakeISM(CubeMesh, Paint(FLinearColor(0.03f, 0.04f, 0.05f), 0.08f, 0.f, S.Glow, 1.f), ETokyoUseKind::Door, true));
		SignISM.Add(S.bSign ? MakeISM(CubeMesh, Paint(S.Sign, 0.4f, 0.f, S.Sign * 3.f, 1.f), ETokyoUseKind::Door, true) : nullptr);
	}
	UInstancedStaticMeshComponent* Frame = MakeISM(CubeMesh, Paint(FLinearColor(0.55f, 0.56f, 0.58f), 0.35f, 0.8f), ETokyoUseKind::None, false);
	UInstancedStaticMeshComponent* Lantern = MakeISM(SphereMesh, Paint(FLinearColor(0.8f, 0.1f, 0.05f), 0.6f, 0.f,
		FLinearColor(1.f, 0.25f, 0.08f) * 4.f, 1.f), ETokyoUseKind::None, false);
	UInstancedStaticMeshComponent* ToriiPost = MakeISM(CylinderMesh, Paint(Vermilion, 0.55f), ETokyoUseKind::None, true);
	UInstancedStaticMeshComponent* ToriiBeam = MakeISM(CubeMesh, Paint(Vermilion, 0.55f), ETokyoUseKind::None, true);
	UInstancedStaticMeshComponent* ToriiTop = MakeISM(CubeMesh, Paint(FLinearColor(0.05f, 0.05f, 0.05f), 0.6f), ETokyoUseKind::None, true);
	// Cua hang Center Gai: hop an chi de tia nhin trung (tuong tac "Vao ..."); kinh, khung, tay nam la hinh hoc o ban do.
	// Hop chi chan tia Visibility (khong chan nhan vat): nhan vat dung sat cua kinh nhu ngoai doi.
	UInstancedStaticMeshComponent* ShopDoor = MakeISM(CubeMesh, nullptr, ETokyoUseKind::Door, true);
	ShopDoor->SetCollisionProfileName(UCollisionProfile::CustomCollisionProfileName);
	ShopDoor->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	ShopDoor->SetCollisionResponseToAllChannels(ECR_Ignore);
	ShopDoor->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	ShopDoor->SetHiddenInGame(true);
	ShopDoor->SetCastShadow(false);

	for (int32 i = 0; i < Doors.Num(); ++i)
	{
		const FTokyoDoor& D = Doors[i];
		const int32 P = FMath::Clamp(static_cast<int32>(D.Place), 0, NumPlaces - 1);
		const FVector Base = D.Location;
		if (D.Style == 1)
		{
			// Location = giua cua o mat kinh (+3 cm); hop day 16 cm phu canh cua (rong 1,0 hoac 1,7 m), cao 2,2 m
			Place(ShopDoor, Base, D.Yaw, FVector(6.f, 0.f, 110.f), FVector(16.f, 150.f, 220.f), i);
			continue;
		}
		Place(DoorISM[P], Base, D.Yaw, FVector(6.f, 0.f, 115.f), FVector(12.f, 110.f, 230.f), i);
		Place(Frame, Base, D.Yaw, FVector(4.f, 0.f, 236.f), FVector(10.f, 130.f, 12.f), i);
		Place(Frame, Base, D.Yaw, FVector(4.f, -60.f, 115.f), FVector(10.f, 10.f, 240.f), i);
		Place(Frame, Base, D.Yaw, FVector(4.f, 60.f, 115.f), FVector(10.f, 10.f, 240.f), i);
		if (SignISM[P])
		{
			Place(SignISM[P], Base, D.Yaw, FVector(14.f, 0.f, 285.f), FVector(22.f, 170.f, 48.f), i);
		}
		if (D.Place == ETokyoPlace::Izakaya)
		{
			Place(Lantern, Base, D.Yaw, FVector(40.f, 95.f, 215.f), FVector(42.f, 42.f, 62.f), i);
			Place(Lantern, Base, D.Yaw, FVector(40.f, -95.f, 215.f), FVector(42.f, 42.f, 62.f), i);
		}
		if (D.Place == ETokyoPlace::Shrine)
		{
			const FVector G(420.f, 0.f, 0.f);
			Place(ToriiPost, Base, D.Yaw, G + FVector(0.f, -170.f, 210.f), FVector(32.f, 32.f, 420.f), i);
			Place(ToriiPost, Base, D.Yaw, G + FVector(0.f, 170.f, 210.f), FVector(32.f, 32.f, 420.f), i);
			Place(ToriiBeam, Base, D.Yaw, G + FVector(0.f, 0.f, 360.f), FVector(24.f, 400.f, 24.f), i);
			Place(ToriiBeam, Base, D.Yaw, G + FVector(0.f, 0.f, 425.f), FVector(36.f, 480.f, 30.f), i);
			Place(ToriiTop, Base, D.Yaw, G + FVector(0.f, 0.f, 447.f), FVector(44.f, 520.f, 16.f), i);
		}
	}

	// ---- Mo hinh bo tron (cua kinh hai canh, hop den bien, den long, torii): khoi cu an di, van giu va cham + bam E
	UStaticMesh* RDoor = RoundMesh(DoorMesh);
	UStaticMesh* RSign = RoundMesh(SignMesh);
	UStaticMesh* RLantern = RoundMesh(LanternMesh);
	UStaticMesh* RTorii = RoundMesh(ToriiMesh);
	if (!RDoor && !RSign && !RLantern && !RTorii)
	{
		return;
	}
	UMaterialInterface* AluM = PropPaint(FLinearColor(0.50f, 0.51f, 0.53f), FLinearColor(0.70f, 0.71f, 0.72f), 0.3f, 0.85f, KMetal);
	UMaterialInterface* TrimM = PropPaint(FLinearColor(0.04f, 0.045f, 0.05f), FLinearColor(0.11f, 0.12f, 0.13f), 0.45f, 0.f, KPlastic);
	UMaterialInterface* ChromeM = PropPaint(FLinearColor(0.62f, 0.63f, 0.64f), FLinearColor(0.82f, 0.82f, 0.83f), 0.22f, 1.f, KMetal);
	UMaterialInterface* BlackM = PropPaint(FLinearColor(0.025f, 0.025f, 0.03f), FLinearColor(0.08f, 0.08f, 0.09f), 0.5f, 0.f, KPaint);
	TArray<TArray<FTransform>> DoorXf, SignXf;
	DoorXf.SetNum(NumPlaces);
	SignXf.SetNum(NumPlaces);
	TArray<FTransform> LanternXf, ToriiXf;
	for (const FTokyoDoor& D : Doors)
	{
		if (D.Style == 1)
		{
			continue;
		}
		const int32 P = FMath::Clamp(static_cast<int32>(D.Place), 0, NumPlaces - 1);
		DoorXf[P].Add(PropXf(D.Location, D.Yaw));
		if (SignISM[P])
		{
			SignXf[P].Add(PropXf(D.Location, D.Yaw));
		}
		if (D.Place == ETokyoPlace::Izakaya)
		{
			LanternXf.Add(PropXf(D.Location, D.Yaw, FVector(40.f, 95.f, 215.f)));
			LanternXf.Add(PropXf(D.Location, D.Yaw, FVector(40.f, -95.f, 215.f)));
		}
		if (D.Place == ETokyoPlace::Shrine)
		{
			ToriiXf.Add(PropXf(D.Location, D.Yaw, FVector(420.f, 0.f, 0.f)));
		}
	}
	for (int32 P = 0; P < NumPlaces; ++P)
	{
		const FPlaceStyle S = StyleFor(static_cast<ETokyoPlace>(P));
		if (RDoor && DoorXf[P].Num() > 0)
		{
			TMap<FString, UMaterialInterface*> M;
			M.Add(TEXT("Door"), PropPaint(FLinearColor(0.03f, 0.04f, 0.05f), FLinearColor(0.05f, 0.06f, 0.07f), 0.08f, 0.f, KPlastic, S.Glow, 1.f));
			M.Add(TEXT("Frame"), AluM);
			M.Add(TEXT("Trim"), TrimM);
			M.Add(TEXT("Metal"), ChromeM);
			MakeVisual(RDoor, M, PropCullDistance)->AddInstances(DoorXf[P], false, false);
			HideOld(DoorISM[P]);
		}
		if (RSign && SignXf[P].Num() > 0)
		{
			TMap<FString, UMaterialInterface*> M;
			M.Add(TEXT("Sign"), PropPaint(S.Sign, ShiftHue(S.Sign, 18.f, 1.35f), 0.4f, 0.f, KPaper, S.Sign * 3.f, 1.f));
			M.Add(TEXT("Trim"), TrimM);
			MakeVisual(RSign, M, PropCullDistance)->AddInstances(SignXf[P], false, false);
			HideOld(SignISM[P]);
		}
	}
	if (RDoor)
	{
		HideOld(Frame);
	}
	if (RLantern && LanternXf.Num() > 0)
	{
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Glow"), PropPaint(FLinearColor(0.70f, 0.07f, 0.035f), FLinearColor(0.92f, 0.30f, 0.09f), 0.6f, 0.f, KPaper,
			FLinearColor(1.f, 0.25f, 0.08f) * 4.f, 1.f));
		M.Add(TEXT("Trim"), BlackM);
		MakeVisual(RLantern, M, PropCullDistance)->AddInstances(LanternXf, false, false);
		HideOld(Lantern);
	}
	if (RTorii && ToriiXf.Num() > 0)
	{
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Body"), PropPaint(FLinearColor(0.62f, 0.08f, 0.025f), FLinearColor(0.86f, 0.22f, 0.05f), 0.55f, 0.f, KPaint));
		M.Add(TEXT("Trim"), BlackM);
		MakeVisual(RTorii, M, PropCullDistance * 2.f)->AddInstances(ToriiXf, false, false);
		HideOld(ToriiPost);
		HideOld(ToriiBeam);
		HideOld(ToriiTop);
	}
}

void ATokyoCity::BuildLamps()
{
	UInstancedStaticMeshComponent* Pole = MakeISM(CylinderMesh, Paint(FLinearColor(0.42f, 0.43f, 0.45f), 0.4f, 0.7f), ETokyoUseKind::None, true);
	UInstancedStaticMeshComponent* Arm = MakeISM(CubeMesh, Paint(FLinearColor(0.42f, 0.43f, 0.45f), 0.4f, 0.7f), ETokyoUseKind::None, false);
	UInstancedStaticMeshComponent* Head = MakeISM(CubeMesh, Paint(FLinearColor(0.9f, 0.9f, 0.88f), 0.3f, 0.f,
		FLinearColor(1.f, 0.93f, 0.8f) * 12.f, 1.f), ETokyoUseKind::None, false);
	Head->SetCastShadow(false);
	for (const FTokyoSpot& S : LampSpots)
	{
		if (S.Variant == 1)
		{
			// cot den Center Gai da dung trong o ban do (Tools/center_gai.py): chi can den diem o UpdateLights
			continue;
		}
		Place(Pole, S.Location, S.Yaw, FVector(0.f, 0.f, 300.f), FVector(14.f, 14.f, 600.f), INDEX_NONE);
		Place(Arm, S.Location, S.Yaw, FVector(60.f, 0.f, 592.f), FVector(120.f, 8.f, 8.f), INDEX_NONE);
		Place(Head, S.Location, S.Yaw, FVector(110.f, 0.f, 585.f), FVector(50.f, 24.f, 12.f), INDEX_NONE);
	}
	// Cot den bo tron: chan de, than thon, canh tay cong, choa giot nuoc (khoi cu an di, cot cu van chan nguoi)
	if (UStaticMesh* RLamp = RoundMesh(LampMesh))
	{
		TArray<FTransform> Xf;
		for (const FTokyoSpot& S : LampSpots)
		{
			if (S.Variant != 1)
			{
				Xf.Add(PropXf(S.Location, S.Yaw));
			}
		}
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Pole"), PropPaint(FLinearColor(0.20f, 0.235f, 0.25f), FLinearColor(0.42f, 0.46f, 0.47f), 0.42f, 0.6f, KPaint));
		M.Add(TEXT("Lamp"), PropPaint(FLinearColor(0.16f, 0.17f, 0.18f), FLinearColor(0.36f, 0.37f, 0.39f), 0.35f, 0.5f, KPaint));
		M.Add(TEXT("Glow"), PropPaint(FLinearColor(0.95f, 0.93f, 0.88f), FLinearColor(1.f, 0.97f, 0.92f), 0.2f, 0.f, KGlow,
			FLinearColor(1.f, 0.93f, 0.8f) * 12.f, 1.f));
		MakeVisual(RLamp, M, PropCullDistance * 1.5f)->AddInstances(Xf, false, false);
		HideOld(Pole);
		HideOld(Arm);
		HideOld(Head);
	}

	for (int32 i = 0; i < LightPoolSize; ++i)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(RootComponent);
		L->IntensityUnits = ELightUnits::Lumens;
		L->Intensity = 0.f;
		L->AttenuationRadius = 1800.f;
		L->CastShadows = false;
		L->SetLightColor(FLinearColor(1.f, 0.92f, 0.8f));
		L->SetVisibility(false);
		L->RegisterComponent();
		LightPool.Add(L);
	}
}

void ATokyoCity::BuildStreetFurniture()
{
	const FLinearColor BodyColors[] =
	{
		FLinearColor(0.85f, 0.85f, 0.83f), FLinearColor(0.7f, 0.08f, 0.06f),
		FLinearColor(0.1f, 0.25f, 0.6f), FLinearColor(0.1f, 0.45f, 0.25f)
	};
	TArray<UInstancedStaticMeshComponent*> Bodies;
	for (const FLinearColor& C : BodyColors)
	{
		Bodies.Add(MakeISM(CubeMesh, Paint(C, 0.35f, 0.2f), ETokyoUseKind::Vending, true));
	}
	UInstancedStaticMeshComponent* Front = MakeISM(CubeMesh, Paint(FLinearColor(0.9f, 0.92f, 0.95f), 0.1f, 0.f,
		FLinearColor(1.f, 1.f, 1.f) * 2.5f, 0.5f), ETokyoUseKind::Vending, true);
	UInstancedStaticMeshComponent* Slot = MakeISM(CubeMesh, Paint(FLinearColor(0.05f, 0.05f, 0.05f), 0.4f), ETokyoUseKind::Vending, true);
	for (int32 i = 0; i < Vending.Num(); ++i)
	{
		const FTokyoSpot& S = Vending[i];
		Place(Bodies[FMath::Abs(S.Variant) % Bodies.Num()], S.Location, S.Yaw, FVector(0.f, 0.f, 91.f), FVector(72.f, 100.f, 182.f), i);
		Place(Front, S.Location, S.Yaw, FVector(37.f, -8.f, 120.f), FVector(4.f, 80.f, 105.f), i);
		Place(Slot, S.Location, S.Yaw, FVector(37.f, 0.f, 25.f), FVector(4.f, 70.f, 22.f), i);
	}
	if (UStaticMesh* RVend = RoundMesh(VendingMesh))
	{
		// than hai tong mau (Color -> Color2 tu duoi len), o kinh sang co 3 hang chai nhieu mau, nut sang, khay lay
		const FLinearColor Body2[] =
		{
			FLinearColor(0.93f, 0.94f, 0.95f), FLinearColor(0.80f, 0.11f, 0.06f),
			FLinearColor(0.13f, 0.36f, 0.72f), FLinearColor(0.17f, 0.53f, 0.30f)
		};
		const FLinearColor Body1[] =
		{
			FLinearColor(0.80f, 0.81f, 0.80f), FLinearColor(0.55f, 0.035f, 0.03f),
			FLinearColor(0.05f, 0.16f, 0.48f), FLinearColor(0.05f, 0.32f, 0.16f)
		};
		constexpr int32 NumBody = UE_ARRAY_COUNT(Body1);
		static_assert(UE_ARRAY_COUNT(Body2) == UE_ARRAY_COUNT(Body1), "Body1/Body2");
		TArray<FTransform> Xf[NumBody];
		for (const FTokyoSpot& S : Vending)
		{
			Xf[FMath::Abs(S.Variant) % NumBody].Add(PropXf(S.Location, S.Yaw));
		}
		for (int32 v = 0; v < NumBody; ++v)
		{
			if (Xf[v].Num() == 0)
			{
				continue;
			}
			TMap<FString, UMaterialInterface*> M;
			M.Add(TEXT("Body"), PropPaint(Body1[v], Body2[v], 0.32f, 0.1f, KPlastic));
			M.Add(TEXT("Panel"), PropPaint(FLinearColor(0.84f, 0.85f, 0.85f), FLinearColor(0.95f, 0.95f, 0.96f), 0.3f, 0.f, KPlastic));
			M.Add(TEXT("Trim"), PropPaint(FLinearColor(0.04f, 0.045f, 0.05f), FLinearColor(0.11f, 0.12f, 0.13f), 0.45f, 0.f, KPlastic));
			M.Add(TEXT("Glow"), PropPaint(FLinearColor(0.9f, 0.93f, 0.97f), FLinearColor(0.98f, 0.99f, 1.f), 0.15f, 0.f, KGlow,
				FLinearColor(1.f, 1.f, 1.f) * 2.5f, 0.5f));
			M.Add(TEXT("Metal"), PropPaint(FLinearColor(0.62f, 0.63f, 0.64f), FLinearColor(0.82f, 0.82f, 0.83f), 0.22f, 1.f, KMetal));
			M.Add(TEXT("Sample"), PropPaint(FLinearColor::White, FLinearColor::White, 0.25f, 0.f, KPlastic));
			MakeVisual(RVend, M, PropCullDistance)->AddInstances(Xf[v], false, false);
		}
		for (UInstancedStaticMeshComponent* B : Bodies)
		{
			HideOld(B);
		}
		HideOld(Front);
		HideOld(Slot);
	}

	UInstancedStaticMeshComponent* Box = MakeISM(CylinderMesh, Paint(FLinearColor(0.75f, 0.05f, 0.04f), 0.35f, 0.1f), ETokyoUseKind::PostBox, true);
	UInstancedStaticMeshComponent* Cap = MakeISM(CubeMesh, Paint(FLinearColor(0.75f, 0.05f, 0.04f), 0.35f, 0.1f), ETokyoUseKind::PostBox, true);
	UInstancedStaticMeshComponent* Plate = MakeISM(CubeMesh, Paint(FLinearColor(0.95f, 0.95f, 0.95f), 0.5f), ETokyoUseKind::PostBox, false);
	for (int32 i = 0; i < PostBoxes.Num(); ++i)
	{
		const FTokyoSpot& S = PostBoxes[i];
		Place(Box, S.Location, S.Yaw, FVector(0.f, 0.f, 60.f), FVector(55.f, 55.f, 120.f), i);
		Place(Cap, S.Location, S.Yaw, FVector(0.f, 0.f, 124.f), FVector(62.f, 62.f, 10.f), i);
		Place(Plate, S.Location, S.Yaw, FVector(27.f, 0.f, 95.f), FVector(3.f, 30.f, 14.f), i);
	}
	if (UStaticMesh* RBox = RoundMesh(PostBoxMesh))
	{
		TArray<FTransform> Xf;
		for (const FTokyoSpot& S : PostBoxes)
		{
			Xf.Add(PropXf(S.Location, S.Yaw));
		}
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Body"), PropPaint(FLinearColor(0.55f, 0.03f, 0.025f), FLinearColor(0.80f, 0.09f, 0.05f), 0.35f, 0.1f, KPaint));
		M.Add(TEXT("Trim"), PropPaint(FLinearColor(0.025f, 0.025f, 0.03f), FLinearColor(0.08f, 0.08f, 0.09f), 0.5f, 0.f, KPaint));
		M.Add(TEXT("Panel"), PropPaint(FLinearColor(0.86f, 0.86f, 0.84f), FLinearColor(0.95f, 0.95f, 0.93f), 0.5f, 0.f, KPaper));
		MakeVisual(RBox, M, PropCullDistance)->AddInstances(Xf, false, false);
		HideOld(Box);
		HideOld(Cap);
		HideOld(Plate);
	}
}

void ATokyoCity::BuildStamps()
{
	UInstancedStaticMeshComponent* Table = MakeISM(CubeMesh, Paint(FLinearColor(0.45f, 0.3f, 0.18f), 0.7f), ETokyoUseKind::Stamp, true);
	UInstancedStaticMeshComponent* Post = MakeISM(CylinderMesh, Paint(FLinearColor(0.3f, 0.3f, 0.3f), 0.5f, 0.6f), ETokyoUseKind::Stamp, true);
	UInstancedStaticMeshComponent* Board = MakeISM(CubeMesh, Paint(FLinearColor(0.8f, 0.1f, 0.08f), 0.4f, 0.f,
		FLinearColor(1.f, 0.2f, 0.1f) * 2.f, 0.6f), ETokyoUseKind::Stamp, true);
	UInstancedStaticMeshComponent* Stamp = MakeISM(CylinderMesh, Paint(FLinearColor(0.1f, 0.1f, 0.12f), 0.5f), ETokyoUseKind::Stamp, false);
	for (int32 i = 0; i < Stamps.Num(); ++i)
	{
		const FTokyoSpot& S = Stamps[i];
		Place(Table, S.Location, S.Yaw, FVector(0.f, 0.f, 45.f), FVector(60.f, 70.f, 90.f), i);
		Place(Post, S.Location, S.Yaw, FVector(-22.f, 0.f, 120.f), FVector(8.f, 8.f, 240.f), i);
		Place(Board, S.Location, S.Yaw, FVector(-22.f, 0.f, 230.f), FVector(6.f, 80.f, 55.f), i);
		Place(Stamp, S.Location, S.Yaw, FVector(8.f, 15.f, 98.f), FVector(8.f, 8.f, 12.f), i);
	}
	if (UStaticMesh* RStand = RoundMesh(StampStandMesh))
	{
		TArray<FTransform> Xf;
		for (const FTokyoSpot& S : Stamps)
		{
			Xf.Add(PropXf(S.Location, S.Yaw));
		}
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Wood"), PropPaint(FLinearColor(0.30f, 0.17f, 0.08f), FLinearColor(0.52f, 0.32f, 0.16f), 0.6f, 0.f, KWood));
		M.Add(TEXT("Trim"), PropPaint(FLinearColor(0.04f, 0.045f, 0.05f), FLinearColor(0.11f, 0.12f, 0.13f), 0.45f, 0.f, KPlastic));
		M.Add(TEXT("Pole"), PropPaint(FLinearColor(0.22f, 0.23f, 0.24f), FLinearColor(0.40f, 0.41f, 0.42f), 0.45f, 0.6f, KPaint));
		M.Add(TEXT("Glow"), PropPaint(FLinearColor(0.8f, 0.1f, 0.07f), FLinearColor(0.95f, 0.35f, 0.12f), 0.4f, 0.f, KPaper,
			FLinearColor(1.f, 0.2f, 0.1f) * 2.f, 0.6f));
		MakeVisual(RStand, M, PropCullDistance)->AddInstances(Xf, false, false);
		HideOld(Table);
		HideOld(Post);
		HideOld(Board);
		HideOld(Stamp);
	}
}

void ATokyoCity::BuildInfos()
{
	if (Infos.Num() == 0)
	{
		return;
	}
	// Bien that (hinh hoc, chu) nam trong o ban do; o day chi co hop an de tia nhin cua nhan vat trung.
	// Chi chan kenh Visibility: khong can duong di, khong do bong.
	UInstancedStaticMeshComponent* Hit = MakeISM(CubeMesh, nullptr, ETokyoUseKind::Look, true);
	Hit->SetCollisionProfileName(UCollisionProfile::CustomCollisionProfileName);
	Hit->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Hit->SetCollisionResponseToAllChannels(ECR_Ignore);
	Hit->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Hit->SetHiddenInGame(true);
	Hit->SetCastShadow(false);
	for (int32 i = 0; i < Infos.Num(); ++i)
	{
		const FTokyoInfo& I = Infos[i];
		Place(Hit, I.Location, I.Yaw, FVector::ZeroVector, I.Box, i);
	}
}

void ATokyoCity::BuildLandmarks()
{
	UMaterialInterface* Bronze = Paint(FLinearColor(0.28f, 0.19f, 0.11f), 0.35f, 0.9f);
	UMaterialInterface* Stone = Paint(FLinearColor(0.48f, 0.47f, 0.45f), 0.9f);
	UMaterialInterface* Dark = Paint(FLinearColor(0.08f, 0.08f, 0.08f), 0.7f);
	UStaticMesh* RDog = RoundMesh(HachikoMesh);
	UStaticMesh* RHead = RoundMesh(MoyaiMesh);
	TArray<UPrimitiveComponent*> DogParts, HeadParts;
	TArray<FTransform> DogXf, HeadXf;
	for (const FTokyoSpot& S : Stamps)
	{
		if (S.Variant == 1)
		{
			// Tuong cho ngoi canh dieu (khong phai ban sao tac pham that), dat sau ban dong dau.
			const FVector B = S.Location + FRotator(0.f, S.Yaw, 0.f).RotateVector(FVector(-230.f, 0.f, 0.f));
			const float Y = S.Yaw;
			DogXf.Add(PropXf(B, Y));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(0.f, 0.f, 70.f), FVector(170.f, 110.f, 140.f), Stone));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(-18.f, 0.f, 166.f), FVector(60.f, 40.f, 52.f), Bronze));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(18.f, 0.f, 188.f), FVector(34.f, 38.f, 66.f), Bronze, FRotator(-15.f, 0.f, 0.f)));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(34.f, 0.f, 232.f), FVector(36.f, 30.f, 30.f), Bronze));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(58.f, 0.f, 226.f), FVector(20.f, 16.f, 14.f), Bronze));
			DogParts.Add(AddPart(ConeMesh, B, Y, FVector(28.f, -10.f, 252.f), FVector(10.f, 8.f, 16.f), Bronze));
			DogParts.Add(AddPart(ConeMesh, B, Y, FVector(28.f, 10.f, 252.f), FVector(10.f, 8.f, 16.f), Bronze));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(32.f, -12.f, 160.f), FVector(10.f, 10.f, 42.f), Bronze));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(32.f, 12.f, 160.f), FVector(10.f, 10.f, 42.f), Bronze));
			DogParts.Add(AddPart(CubeMesh, B, Y, FVector(-52.f, 0.f, 150.f), FVector(22.f, 6.f, 6.f), Bronze, FRotator(30.f, 0.f, 0.f)));
		}
		else if (S.Variant == 2)
		{
			// Tuong dau da kieu Moyai (cach dieu).
			// (Dau #3 Center Gai: cong vom dung theo anh that nam trong o ban do - Tools/center_gai.py.)
			const FVector B = S.Location + FRotator(0.f, S.Yaw, 0.f).RotateVector(FVector(-250.f, 0.f, 0.f));
			const float Y = S.Yaw;
			HeadXf.Add(PropXf(B, Y));
			HeadParts.Add(AddPart(CubeMesh, B, Y, FVector(0.f, 0.f, 20.f), FVector(140.f, 150.f, 40.f), Stone));
			HeadParts.Add(AddPart(CubeMesh, B, Y, FVector(0.f, 0.f, 160.f), FVector(100.f, 120.f, 240.f), Stone));
			HeadParts.Add(AddPart(CubeMesh, B, Y, FVector(60.f, 0.f, 165.f), FVector(30.f, 28.f, 80.f), Stone));
			HeadParts.Add(AddPart(CubeMesh, B, Y, FVector(52.f, -26.f, 215.f), FVector(6.f, 22.f, 12.f), Dark));
			HeadParts.Add(AddPart(CubeMesh, B, Y, FVector(52.f, 26.f, 215.f), FVector(6.f, 22.f, 12.f), Dark));
			HeadParts.Add(AddPart(CubeMesh, B, Y, FVector(52.f, 0.f, 105.f), FVector(6.f, 50.f, 10.f), Dark));
		}
	}
	// Tuong dieu khac muot (SDF): cho ngoi cach dieu bang dong co gi xanh, dau da Moyai cach dieu; khoi cu an, van chan
	if (RDog && DogXf.Num() > 0)
	{
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Bronze"), PropPaint(FLinearColor(0.20f, 0.13f, 0.07f), FLinearColor(0.36f, 0.25f, 0.14f), 0.38f, 0.9f, KBronze));
		M.Add(TEXT("Stone"), PropPaint(FLinearColor(0.40f, 0.39f, 0.37f), FLinearColor(0.58f, 0.56f, 0.53f), 0.85f, 0.f, KStone));
		MakeVisual(RDog, M, PropCullDistance * 2.f)->AddInstances(DogXf, false, false);
		for (UPrimitiveComponent* C : DogParts)
		{
			HideOld(C);
		}
	}
	if (RHead && HeadXf.Num() > 0)
	{
		TMap<FString, UMaterialInterface*> M;
		M.Add(TEXT("Stone"), PropPaint(FLinearColor(0.36f, 0.35f, 0.32f), FLinearColor(0.55f, 0.53f, 0.48f), 0.9f, 0.f, KStone));
		M.Add(TEXT("Plinth"), PropPaint(FLinearColor(0.45f, 0.44f, 0.42f), FLinearColor(0.60f, 0.59f, 0.57f), 0.85f, 0.f, KStone));
		MakeVisual(RHead, M, PropCullDistance * 2.f)->AddInstances(HeadXf, false, false);
		for (UPrimitiveComponent* C : HeadParts)
		{
			HideOld(C);
		}
	}
}

void ATokyoCity::BuildPosters()
{
	UStaticMesh* RPoster = RoundMesh(PosterMesh);
	if (!RPoster || Posters.Num() == 0)
	{
		return;
	}
	// Giay (slot Poster) giu M_TokyoPoster gan luc nhap; bang dinh mau giay ngam vang
	TMap<FString, UMaterialInterface*> M;
	M.Add(TEXT("Tape"), PropPaint(FLinearColor(0.86f, 0.84f, 0.74f), FLinearColor(0.95f, 0.94f, 0.88f), 0.6f, 0.f, KPaper));
	UInstancedStaticMeshComponent* C = MakeVisual(RPoster, M, DetailCullDistance, true);
	// So lieu tung instance 0 = o atlas (M_TokyoPoster: PerInstanceCustomData 0; am = chon ngau nhien)
	C->SetNumCustomDataFloats(1);
	TArray<FTransform> Xf;
	Xf.Reserve(Posters.Num());
	for (int32 i = 0; i < Posters.Num(); ++i)
	{
		Xf.Add(PropXf(Posters[i].Location, Posters[i].Yaw, FVector::ZeroVector, PosterRoll.IsValidIndex(i) ? PosterRoll[i] : 0.f));
	}
	C->AddInstances(Xf, false, false);
	for (int32 i = 0; i < Posters.Num(); ++i)
	{
		C->SetCustomDataValue(i, 0, static_cast<float>(Posters[i].Variant), false);
	}
	C->MarkRenderStateDirty();
}

void ATokyoCity::BuildNoren()
{
	UStaticMesh* RNoren = RoundMesh(NorenMesh);
	if (!RNoren)
	{
		return;
	}
	TArray<FTransform> Xf;
	for (const FTokyoDoor& D : Doors)
	{
		if (D.Style == 1)
		{
			continue;
		}
		const bool bIzakaya = D.Place == ETokyoPlace::Izakaya;
		const float Roll01 = static_cast<float>(static_cast<uint32>(D.Seed) * 2654435761u >> 8) / 16777216.f;
		if (bIzakaya || (D.Place == ETokyoPlace::Restaurant && Roll01 < NorenRestaurantChance))
		{
			Xf.Add(PropXf(D.Location, D.Yaw));
		}
	}
	if (Xf.Num() == 0)
	{
		return;
	}
	// Vai (slot Cloth) giu M_TokyoCloth gan luc nhap; thanh tre va moc
	TMap<FString, UMaterialInterface*> M;
	M.Add(TEXT("Wood"), PropPaint(FLinearColor(0.42f, 0.30f, 0.14f), FLinearColor(0.62f, 0.48f, 0.26f), 0.6f, 0.f, KWood));
	M.Add(TEXT("Trim"), PropPaint(FLinearColor(0.025f, 0.025f, 0.03f), FLinearColor(0.08f, 0.08f, 0.09f), 0.5f, 0.f, KPaint));
	MakeVisual(RNoren, M, DetailCullDistance, true)->AddInstances(Xf, false, false);
}

void ATokyoCity::SpawnCars()
{
	if (CarMesh.IsNull())
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chua co mo hinh xe (CarMesh): bo qua xe dau san."));
		return;
	}
	UWorld* World = GetWorld();
	// Mau xe thuong gap o Tokyo (mau co so tuyen tinh, do kim loai): trang ngoc trai, bac, den, xam, do, xanh dam, xanh nhat.
	struct FCarColor
	{
		FLinearColor Color;
		float Metallic;
	};
	static const FCarColor Palette[] = {
		{ FLinearColor(0.78f, 0.78f, 0.76f), 0.25f },
		{ FLinearColor(0.80f, 0.80f, 0.80f), 0.0f },
		{ FLinearColor(0.52f, 0.53f, 0.55f), 0.9f },
		{ FLinearColor(0.012f, 0.012f, 0.014f), 0.5f },
		{ FLinearColor(0.08f, 0.085f, 0.09f), 0.8f },
		{ FLinearColor(0.33f, 0.012f, 0.018f), 0.6f },
		{ FLinearColor(0.018f, 0.035f, 0.11f), 0.7f },
		{ FLinearColor(0.22f, 0.36f, 0.45f), 0.4f },
	};
	int32 ColorIndex = 0;
	auto SpawnOne = [this, World, &ColorIndex](const FVector& Location, float Yaw)
	{
		const FTransform T(FRotator(0.f, Yaw, 0.f), Location + FVector(0.f, 0.f, 80.f));
		ATokyoCar* Car = World->SpawnActorDeferred<ATokyoCar>(ATokyoCar::StaticClass(), T, nullptr, nullptr,
			ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding);
		if (Car)
		{
			Car->CarMesh = CarMesh;
			Car->CarAnimClass = CarAnimClass;
			if (!CarPaintMaterial.IsNull())
			{
				const FCarColor& C = Palette[(ColorIndex * 5 + 3) % UE_ARRAY_COUNT(Palette)];
				Car->PaintMaterial = CarPaintMaterial;
				Car->PaintColor = C.Color;
				Car->PaintMetallic = C.Metallic;
			}
			++ColorIndex;
			Car->FinishSpawning(T);
		}
		return Car != nullptr;
	};

	if (bHasCarSpawn)
	{
		SpawnOne(CarSpawn, CarSpawnYaw);
	}
	TArray<int32> Order;
	for (int32 i = 0; i < Parking.Num(); ++i)
	{
		Order.Add(i);
	}
	const FVector From = Spawn;
	Order.Sort([this, From](int32 A, int32 B)
	{
		return FVector::DistSquared2D(Parking[A].Location, From) < FVector::DistSquared2D(Parking[B].Location, From);
	});
	int32 Count = 0;
	for (int32 Idx : Order)
	{
		if (Count >= ParkedCars)
		{
			break;
		}
		if (SpawnOne(Parking[Idx].Location, Parking[Idx].Yaw))
		{
			++Count;
		}
	}
}

// ------------------------------------------------------------------ chay

void ATokyoCity::BeginPlay()
{
	Super::BeginPlay();
	GCity = this;
	bLoaded = LoadWorld();
	if (!bLoaded)
	{
		return;
	}
	BuildDoors();
	BuildLamps();
	BuildStreetFurniture();
	BuildStamps();
	BuildInfos();
	BuildLandmarks();
	BuildPosters();
	BuildNoren();
	BuildBounds();
	SpawnCars();
}

void ATokyoCity::BuildBounds()
{
	// Tuong vo hinh quanh vung co du lieu ban do: ngoai do chi con via he trong, khong co nha.
	if (!PlayBounds.bIsValid)
	{
		return;
	}
	const FVector2D Min = PlayBounds.Min;
	const FVector2D Max = PlayBounds.Max;
	const FVector2D Center = PlayBounds.GetCenter();
	const float Half = 50.f;       // tuong day 1 m
	const float Height = 30000.f;  // cao 300 m, du chan ca xe bay qua doc
	struct FWall { FVector Location; FVector Extent; };
	const FWall Walls[] = {
		{ FVector(Min.X - Half, Center.Y, Height * 0.5f), FVector(Half, (Max.Y - Min.Y) * 0.5f + 2.f * Half, Height * 0.5f) },
		{ FVector(Max.X + Half, Center.Y, Height * 0.5f), FVector(Half, (Max.Y - Min.Y) * 0.5f + 2.f * Half, Height * 0.5f) },
		{ FVector(Center.X, Min.Y - Half, Height * 0.5f), FVector((Max.X - Min.X) * 0.5f + 2.f * Half, Half, Height * 0.5f) },
		{ FVector(Center.X, Max.Y + Half, Height * 0.5f), FVector((Max.X - Min.X) * 0.5f + 2.f * Half, Half, Height * 0.5f) },
	};
	for (const FWall& W : Walls)
	{
		UBoxComponent* Box = NewObject<UBoxComponent>(this);
		Box->SetupAttachment(Root);
		Box->SetBoxExtent(W.Extent, false);
		Box->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
		Box->SetHiddenInGame(true);
		Box->SetCanEverAffectNavigation(false);
		Box->RegisterComponent();
		Box->SetWorldLocation(W.Location);
	}
}

void ATokyoCity::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bLoaded)
	{
		return;
	}
	LightTimer -= DeltaSeconds;
	if (LightTimer <= 0.f)
	{
		LightTimer = 0.25f;
		UpdateLights();
	}

	ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(GetWorld()->GetFirstPlayerController());
	if (PC && PC->Travel && !PC->IsIndoors() && !PC->IsDriving())
	{
		if (FVector::Dist2D(PC->GetPlayerLocation(), ScrambleCenter) < 900.f)
		{
			PC->Travel->MarkDone(TEXT("scramble"));
		}
	}
}

void ATokyoCity::UpdateLights()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager)
	{
		return;
	}
	const FVector View = PC->PlayerCameraManager->GetCameraLocation();
	const ATokyoDayNight* DN = ATokyoDayNight::Get(this);
	const float Night = DN ? DN->GetNight() : 0.f;
	const bool bIndoors = View.Z < -50000.f;

	TArray<TPair<float, int32>> Near;
	if (Night > 0.02f && !bIndoors)
	{
		const float Range2 = FMath::Square(LightRange);
		for (int32 i = 0; i < LampHeads.Num(); ++i)
		{
			const float D2 = static_cast<float>(FVector::DistSquared2D(LampHeads[i], View));
			if (D2 < Range2)
			{
				Near.Emplace(D2, i);
			}
		}
		Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	}
	for (int32 k = 0; k < LightPool.Num(); ++k)
	{
		UPointLightComponent* L = LightPool[k];
		if (k < Near.Num())
		{
			const float Dist = FMath::Sqrt(Near[k].Key);
			const float Fade = 1.f - FMath::SmoothStep(LightRange * 0.6f, LightRange, Dist);
			L->SetWorldLocation(LampHeads[Near[k].Value]);
			L->SetIntensity(LampLumens * Night * Fade);
			L->SetVisibility(true);
		}
		else if (L->IsVisible())
		{
			L->SetVisibility(false);
		}
	}
}

// ------------------------------------------------------------------ tuong tac

bool ATokyoCity::GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const
{
	const FISMInfo* Info = ISMInfo.Find(Hit.GetComponent());
	if (!Info || Info->Kind == ETokyoUseKind::None || !Info->Entries.IsValidIndex(Hit.Item))
	{
		return false;
	}
	const int32 Entry = Info->Entries[Hit.Item];
	OutUse.Kind = Info->Kind;
	OutUse.Index = Entry;
	switch (Info->Kind)
	{
	case ETokyoUseKind::Door:
	{
		if (!Doors.IsValidIndex(Entry))
		{
			return false;
		}
		const FTokyoDoor& D = Doors[Entry];
		OutUse.Prompt = FString::Printf(TEXT("Vào %s"), *TokyoData::PlaceName(D.Place, D.Sub));
		if (D.Floors > 1)
		{
			OutUse.Prompt += FString::Printf(TEXT("  (%d tầng)"), D.Floors);
		}
		return true;
	}
	case ETokyoUseKind::Vending:
		OutUse.Prompt = TEXT("Máy bán nước tự động");
		return true;
	case ETokyoUseKind::PostBox:
		OutUse.Prompt = TEXT("Hòm thư: gửi bưu thiếp");
		return true;
	case ETokyoUseKind::Stamp:
	{
		if (!Stamps.IsValidIndex(Entry))
		{
			return false;
		}
		const TArray<FString>& Names = TokyoData::StampNames();
		const int32 Id = Stamps[Entry].Variant;
		OutUse.Param = Id;
		OutUse.Prompt = FString::Printf(TEXT("Đóng dấu: %s"), Names.IsValidIndex(Id) ? *Names[Id] : TEXT("?"));
		return true;
	}
	case ETokyoUseKind::Look:
	{
		if (!Infos.IsValidIndex(Entry))
		{
			return false;
		}
		OutUse.Prompt = FString::Printf(TEXT("Xem: %s"), *Infos[Entry].Name);
		return true;
	}
	default:
		return false;
	}
}

void ATokyoCity::DoUse(ATokyoPlayerController* PC, const FTokyoUse& Use)
{
	if (!PC)
	{
		return;
	}
	switch (Use.Kind)
	{
	case ETokyoUseKind::Door:
		if (Doors.IsValidIndex(Use.Index))
		{
			PC->EnterBuilding(Doors[Use.Index]);
		}
		break;
	case ETokyoUseKind::Vending:
		PC->OpenShop(TokyoMenu::Vending);
		break;
	case ETokyoUseKind::PostBox:
		PC->PostCard();
		break;
	case ETokyoUseKind::Stamp:
		PC->CollectStamp(Use.Param);
		break;
	case ETokyoUseKind::Look:
		if (Infos.IsValidIndex(Use.Index))
		{
			PC->ShowInfo(Infos[Use.Index].Name, Infos[Use.Index].Text);
		}
		break;
	default:
		break;
	}
}

bool ATokyoCity::GetStampLocation(int32 Id, FVector& OutLocation) const
{
	for (const FTokyoSpot& S : Stamps)
	{
		if (S.Variant == Id)
		{
			OutLocation = S.Location;
			return true;
		}
	}
	return false;
}
