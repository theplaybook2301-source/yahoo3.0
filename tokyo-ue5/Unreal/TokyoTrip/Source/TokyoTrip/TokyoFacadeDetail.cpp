#include "TokyoFacadeDetail.h"
#include "TokyoTrip.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	const FName FacadeTag(TEXT("TokyoFacade"));

	// Moi hang trong file nhi phan: X, Y, Z (cm), yaw (do), sx, sy, sz, loai - 8 so float32 little-endian.
	constexpr int32 RowFloats = 8;

	// Nhan khoang cat theo muc do hoa: Thap, Trung binh, Cao, Rat cao, Dien anh (TokyoGraphics).
	const float QualityCullScale[5] = { 0.45f, 0.65f, 0.85f, 1.0f, 1.4f };
}

ATokyoFacadeDetail::ATokyoFacadeDetail()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	RootComponent = Root;
}

void ATokyoFacadeDetail::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	// Trong editor dung ngay de xem truoc; khi choi, BeginPlay dung lai (component la Transient, khong luu vao level).
	UWorld* World = GetWorld();
	if (World && !World->IsGameWorld() && !IsTemplate())
	{
		Rebuild();
	}
}

void ATokyoFacadeDetail::BeginPlay()
{
	Super::BeginPlay();
	Rebuild();
}

void ATokyoFacadeDetail::ClearBuilt()
{
	TInlineComponentArray<UActorComponent*> Comps(this);
	for (UActorComponent* C : Comps)
	{
		if (C && C != Root && C->ComponentHasTag(FacadeTag))
		{
			C->DestroyComponent();
		}
	}
	Parts.Reset();
	PartCull.Reset();
	InstanceCount = 0;
}

UStaticMesh* ATokyoFacadeDetail::ResolveMesh(int32 Index, const FString& Name) const
{
	if (ModuleMeshes.IsValidIndex(Index) && !ModuleMeshes[Index].IsNull())
	{
		if (UStaticMesh* Mesh = ModuleMeshes[Index].LoadSynchronous())
		{
			return Mesh;
		}
	}
	if (Name.IsEmpty())
	{
		return nullptr;
	}
	// tokyo_import.py nhap moi glb vao mot thu muc rieng cung ten
	const FString Guess = FString::Printf(TEXT("/Game/Tokyo/Facade/%s/%s.%s"), *Name, *Name, *Name);
	return TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(Guess)).LoadSynchronous();
}

FTransform ATokyoFacadeDetail::ModuleInstance(const FVector& Location, float Yaw, const FVector& Scale) const
{
	// Giong ATokyoStreetDressing::PropInstance nhung ty le theo tung truc cua mo-dun (x doc tuong, y ra ngoai, z len):
	// dinh mesh * Scale(s, s*doixung, s) * Quay(MeshYaw) -> truc mo-dun trong Unreal, roi ty le, quay, dat vi tri.
	const float Mirror = MeshMirrorY < 0.f ? -1.f : 1.f;
	const FMatrix Desired =
		FScaleMatrix(FVector(MeshScale, MeshScale * Mirror, MeshScale)) *
		FRotationMatrix(FRotator(0.f, MeshYaw, 0.f)) *
		FScaleMatrix(Scale) *
		FRotationMatrix(FRotator(0.f, Yaw, 0.f)) *
		FTranslationMatrix(Location);
	// Component da mang doi xung (1, Mirror, 1): instance = Desired * nghich dao (chinh no).
	return FTransform(Desired * FScaleMatrix(FVector(1.f, Mirror, 1.f)));
}

void ATokyoFacadeDetail::Rebuild()
{
	ClearBuilt();

	const FString HeaderPath = FPaths::ProjectContentDir() / FacadeFile;
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *HeaderPath))
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chi tiet mat tien: khong doc duoc %s (chay Tools/build_tiles.py)"), *HeaderPath);
		return;
	}
	TSharedPtr<FJsonObject> Json;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Json) || !Json.IsValid())
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chi tiet mat tien: %s khong phai JSON hop le"), *HeaderPath);
		return;
	}
	const TArray<TSharedPtr<FJsonValue>>* Modules = nullptr;
	FString RowsFile;
	if (!Json->TryGetArrayField(TEXT("modules"), Modules) || !Modules || !Json->TryGetStringField(TEXT("rows_file"), RowsFile))
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chi tiet mat tien: %s thieu \"modules\" hoac \"rows_file\""), *HeaderPath);
		return;
	}

	const FString RowsPath = FPaths::GetPath(HeaderPath) / RowsFile;
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *RowsPath))
	{
		UE_LOG(LogTokyo, Warning, TEXT("Chi tiet mat tien: khong doc duoc %s"), *RowsPath);
		return;
	}
	const int32 NumRows = Bytes.Num() / (RowFloats * static_cast<int32>(sizeof(float)));
	TArray<float> Rows;
	Rows.SetNumUninitialized(NumRows * RowFloats);
	if (NumRows > 0)
	{
		FMemory::Memcpy(Rows.GetData(), Bytes.GetData(), NumRows * RowFloats * sizeof(float));
	}

	const int32 NumKinds = Modules->Num();
	TArray<TArray<FTransform>> Xf;
	Xf.SetNum(NumKinds);
	for (int32 r = 0; r < NumRows; ++r)
	{
		const float* R = Rows.GetData() + r * RowFloats;
		const int32 Kind = FMath::RoundToInt(R[7]);
		if (!Xf.IsValidIndex(Kind))
		{
			continue;
		}
		Xf[Kind].Add(ModuleInstance(FVector(R[0], R[1], R[2]), R[3], FVector(R[4], R[5], R[6])));
	}

	int32 Missing = 0;
	for (int32 k = 0; k < NumKinds; ++k)
	{
		if (Xf[k].Num() == 0)
		{
			continue;
		}
		FString Name;
		double Cull = 30000.0;
		const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
		const TSharedPtr<FJsonValue>& Entry = (*Modules)[k];
		if (Entry.IsValid() && Entry->TryGetArray(Pair) && Pair && Pair->Num() >= 2 && (*Pair)[0].IsValid() && (*Pair)[1].IsValid())
		{
			Name = (*Pair)[0]->AsString();
			Cull = (*Pair)[1]->AsNumber();
		}
		UStaticMesh* Mesh = ResolveMesh(k, Name);
		if (!Mesh)
		{
			++Missing;
			UE_LOG(LogTokyo, Warning, TEXT("Chi tiet mat tien: chua co mesh %s (chay Tools/make_props.py roi tokyo_import.py)"), *Name);
			continue;
		}
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this,
			MakeUniqueObjectName(this, UInstancedStaticMeshComponent::StaticClass(), FName(*Name)), RF_Transient);
		C->SetMobility(EComponentMobility::Static);
		C->SetupAttachment(Root);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(true);
		// Doi xung (neu truc nhap glb can) dat o component de moi instance co dinh thuc duong.
		C->SetRelativeScale3D(FVector(1.f, MeshMirrorY < 0.f ? -1.f : 1.f, 1.f));
		C->ComponentTags.Add(FacadeTag);
		C->RegisterComponent();
		C->AddInstances(Xf[k], false, false);
		Parts.Add(C);
		PartCull.Add(static_cast<float>(Cull));
		InstanceCount += Xf[k].Num();
	}
	ApplyCulling();
	UE_LOG(LogTokyo, Log, TEXT("Chi tiet mat tien: %d mo-dun, %d loai mesh (thieu %d)"), InstanceCount, Parts.Num(), Missing);
}

void ATokyoFacadeDetail::ApplyCulling()
{
	for (int32 i = 0; i < Parts.Num(); ++i)
	{
		UInstancedStaticMeshComponent* C = Parts[i];
		if (!C)
		{
			continue;
		}
		C->SetCullDistances(0, FMath::RoundToInt(PartCull[i] * CullDistanceScale));
		const bool bSmall = PartCull[i] < SmallDetailCullDistance;
		C->SetCastShadow(!bSmall || bSmallDetailShadows);
	}
}

void ATokyoFacadeDetail::ApplyQuality(int32 Level)
{
	const int32 L = FMath::Clamp(Level, 0, 4);
	CullDistanceScale = QualityCullScale[L];
	// Muc Thap / Trung binh: cuc nong, ong nuoc, chup thong gio khong do bong (bot trang VSM phai ve)
	bSmallDetailShadows = L >= 2;
	ApplyCulling();
}
