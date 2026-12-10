// Doc MapData/shibuya_world.json va dat moi thu "song" tren pho: 1.783 cua vao nha, den duong
// (bat luc toi, chi bat that ~48 den gan nguoi choi), may ban nuoc, hom thu, diem dong dau,
// cong torii, tuong Hachiko, xe dau o bai do xe that.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoData.h"
#include "TokyoUsable.h"
#include "TokyoCity.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UPointLightComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USkeletalMesh;
class UAnimInstance;

struct FTokyoSpot
{
	FVector Location = FVector::ZeroVector;
	float Yaw = 0.f;
	int32 Variant = 0;
};

// Diem xem thong tin tren pho (bang ban do, bien bao, cong vom): hop an chi chan tia nhin, bam E hien chu.
struct FTokyoInfo
{
	FVector Location = FVector::ZeroVector;  // tam hop (cm)
	float Yaw = 0.f;                         // huong mat bien
	FVector Box = FVector(30.f, 60.f, 60.f); // day, rong, cao (cm)
	FString Name;
	FString Text;
};

UCLASS()
class TOKYOTRIP_API ATokyoCity : public AActor, public ITokyoUsable
{
	GENERATED_BODY()

public:
	ATokyoCity();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	virtual bool GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const override;
	virtual void DoUse(ATokyoPlayerController* PC, const FTokyoUse& Use) override;

	/** Duong dan file the gioi, tinh tu thu muc Content. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo")
	FString WorldFile = TEXT("MapData/shibuya_world.json");

	/** Vat lieu son don gian (Color, Roughness, Metallic, Glow, GlowAtNight) do tokyo_import.py tao. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo")
	TSoftObjectPtr<UMaterialInterface> PaintMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	TSoftObjectPtr<USkeletalMesh> CarMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	TSoftClassPtr<UAnimInstance> CarAnimClass;

	/** Son clear coat cho xe (M_TokyoCarPaint); moi xe mot mau xe pho bien o Tokyo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	TSoftObjectPtr<UMaterialInterface> CarPaintMaterial;

	/** So xe dau san o cac bai do xe that gan diem xuat phat (cong them 1 xe canh diem xuat phat). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Car")
	int32 ParkedCars = 6;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Lights")
	int32 LightPoolSize = 48;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Lights")
	float LightRange = 9000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Lights")
	float LampLumens = 4000.f;

	static ATokyoCity* Get(const UObject* WorldContext);

	/** Vat lieu mau (dung chung, co cache). Interior cung dung ham nay. */
	static UMaterialInterface* GetPaint(const UObject* WorldContext, const FLinearColor& Color, float Roughness = 0.6f,
		float Metallic = 0.f, const FLinearColor& Glow = FLinearColor::Black, float GlowAtNight = 0.f);

	bool IsLoaded() const { return bLoaded; }
	const TArray<FTokyoDoor>& GetDoors() const { return Doors; }
	int32 NumStamps() const { return Stamps.Num(); }
	bool GetStampLocation(int32 Id, FVector& OutLocation) const;
	FVector GetSpawnLocation() const { return Spawn; }
	float GetSpawnYaw() const { return SpawnYaw; }
	int32 NumLamps() const { return LampSpots.Num(); }

	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> CylinderMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> SphereMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> ConeMesh;

private:
	bool LoadWorld();
	UMaterialInterface* Paint(const FLinearColor& Color, float Roughness = 0.6f, float Metallic = 0.f,
		const FLinearColor& Glow = FLinearColor::Black, float GlowAtNight = 0.f);
	UInstancedStaticMeshComponent* MakeISM(UStaticMesh* Mesh, UMaterialInterface* Material, ETokyoUseKind Kind, bool bCollide);
	void Place(UInstancedStaticMeshComponent* ISM, const FVector& Base, float Yaw, const FVector& Offset, const FVector& SizeCm, int32 Entry);
	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, const FVector& Base, float Yaw, const FVector& Offset, const FVector& SizeCm,
		UMaterialInterface* Material, const FRotator& ExtraRot = FRotator::ZeroRotator);
	void BuildDoors();
	void BuildLamps();
	void BuildStreetFurniture();
	void BuildStamps();
	void BuildInfos();
	void BuildLandmarks();
	void BuildBounds();
	void SpawnCars();
	void UpdateLights();

	struct FISMInfo
	{
		ETokyoUseKind Kind = ETokyoUseKind::None;
		TArray<int32> Entries;
	};

	UPROPERTY(VisibleAnywhere, Category = "Tokyo") TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> ISMs;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> LightPool;
	UPROPERTY(Transient) TMap<uint32, TObjectPtr<UMaterialInstanceDynamic>> PaintCache;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> PaintBase;

	TMap<const UPrimitiveComponent*, FISMInfo> ISMInfo;
	TArray<FTokyoDoor> Doors;
	TArray<FTokyoSpot> LampSpots; // chan cot den, Yaw = huong ra duong
	TArray<FVector> LampHeads;
	TArray<FTokyoSpot> Vending;
	TArray<FTokyoSpot> PostBoxes;
	TArray<FTokyoSpot> Parking;
	TArray<FTokyoSpot> Stamps; // Variant = id dau
	TArray<FTokyoInfo> Infos;  // "infos" trong file the gioi (Tools/center_gai_infra.py)
	FVector Spawn = FVector(0.f, 0.f, 120.f);
	float SpawnYaw = 0.f;
	FVector CarSpawn = FVector::ZeroVector;
	float CarSpawnYaw = 0.f;
	bool bHasCarSpawn = false;
	FVector ScrambleCenter = FVector::ZeroVector;
	FBox2D PlayBounds = FBox2D(ForceInit); // vung choi (cm), tu "bounds" trong file the gioi
	bool bLoaded = false;
	float LightTimer = 0.f;
};
