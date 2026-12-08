// Do vat song dong cua pho: hang cay (keyaki, ginkgo, phong), xe buyt dau ben duong bat den,
// va anh sang mau tu 17 man hinh LED lon chieu xuong mat duong, xe, mat tien (RectLight doi mau
// theo khung hinh dang chieu, cung cong thuc voi vat lieu M_TokyoScreen).
// Doc tu MapData/shibuya_world.json ("trees", "buses", "screens", "screen_frames").
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoStreetDressing.generated.h"

class UInstancedStaticMeshComponent;
class URectLightComponent;
class USpotLightComponent;
class UPointLightComponent;
class UStaticMesh;

USTRUCT()
struct FTokyoScreenInfo
{
	GENERATED_BODY()

	UPROPERTY() FVector Center = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() float Width = 100.f;
	UPROPERTY() float Height = 100.f;
	UPROPERTY() int32 Id = 0;
};

USTRUCT()
struct FTokyoBusInfo
{
	GENERATED_BODY()

	UPROPERTY() FVector Location = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() int32 Variant = 0;
};

UCLASS()
class TOKYOTRIP_API ATokyoStreetDressing : public AActor
{
	GENERATED_BODY()

public:
	ATokyoStreetDressing();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual bool ShouldTickIfViewportsOnly() const override { return true; }

	/** Duong dan file the gioi, tinh tu thu muc Content. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo")
	FString WorldFile = TEXT("MapData/shibuya_world.json");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	TSoftObjectPtr<UStaticMesh> TreeKeyaki;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	TSoftObjectPtr<UStaticMesh> TreeGinkgo;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	TSoftObjectPtr<UStaticMesh> TreeMaple;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	TSoftObjectPtr<UStaticMesh> BusMesh;

	/** Phep quay/doi xung/ty le dua mesh glb (truc glTF) ve truc the gioi; tokyo_import.py dat giong cac o ban do. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float MeshYaw = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float MeshMirrorY = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float MeshScale = 1.f;

	/** Xa hon khoang nay (cm) cay khong ve nua. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float TreeCullDistance = 45000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float BusCullDistance = 35000.f;

	/** La chi rung theo gio (World Position Offset) trong khoang nay de nhe GPU va bong VSM. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	int32 WindDistance = 6000;

	/** Man hinh LED: do sang (nit) cua diem anh trang luc dem, giong ScreenGlow cua M_TokyoScreen. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Screens")
	bool bScreenLights = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Screens")
	float ScreenNits = 600.f;

	/** Ban ngay man hinh sang gap bao nhieu lan ban dem (ScreenDay cua vat lieu). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Screens")
	float ScreenDayFactor = 5.f;

	/** Giay moi khung hinh (ScreenPeriod cua vat lieu). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Screens")
	float ScreenPeriod = 8.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Screens")
	float ScreenLightRange = 9000.f;

	/** Do bong anh sang man hinh (dat hon, dep hon: cau vuot, xe, cay do bong mau len duong). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Screens")
	bool bScreenShadows = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Buses")
	bool bBusLights = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Buses")
	float BusHeadLumens = 1600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Buses")
	float BusTailLumens = 90.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Buses")
	float BusLightRange = 12000.f;

	/** Dung lai toan bo (goi tu tokyo_import.py hoac nut trong Details). */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Tokyo")
	void Rebuild();

	/** Khung hinh (0..15) dang chieu va he so mo dan khi doi khung (0..1). Phai khop SCREEN_UV/SCREEN trong tokyo_import.py. */
	static int32 ScreenFrame(float Clock, int32 Id, float Period, float& OutFade);

	int32 NumTrees() const { return TreeCount; }

private:
	bool LoadWorld(TArray<TArray<double>>& Trees);
	void ClearBuilt();
	UInstancedStaticMeshComponent* MakeVisual(UStaticMesh* Mesh, const TCHAR* Name, float CullDistance, bool bWind);
	UInstancedStaticMeshComponent* MakeBlocker(UStaticMesh* Shape, const TCHAR* Name);
	FTransform PropInstance(const FVector& Location, float Yaw, float Scale) const;
	void BuildTrees(const TArray<TArray<double>>& Trees);
	void BuildBuses();
	void BuildScreenLights();
	void UpdateLights(bool bForce);

	UPROPERTY(VisibleAnywhere, Category = "Tokyo") TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CubeShape;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CylinderShape;
	UPROPERTY(Transient) TArray<TObjectPtr<URectLightComponent>> ScreenLights;
	UPROPERTY(Transient) TArray<TObjectPtr<USpotLightComponent>> BusHeadLights;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> BusTailLights;
	UPROPERTY(Transient) TArray<FTokyoScreenInfo> Screens;
	UPROPERTY(Transient) TArray<FTokyoBusInfo> Buses;

	TArray<FLinearColor> FrameColors;
	int32 TreeCount = 0;
	float LightTimer = 0.f;
};
