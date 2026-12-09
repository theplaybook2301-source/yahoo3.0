// Chi tiet mat tien bang hinh khoi that: vien/khung cua so nho ra khoi tuong, nep va lam nhom cua tuong kinh,
// dai spandrel, mai hat nang, cuc nong may lanh tren gia do, ong thoat nuoc mua, chup thong gio, nep kinh va mai
// che cua hang, mai dua loi vao. Tools/build_tiles.py (facade_details.py) tinh vi tri trung dung luoi cua so cua
// shader M_TokyoFacade va ghi MapData/shibuya_facade.json; actor nay dung moi loai mo-dun thanh mot Instanced
// Static Mesh (mesh Nanite do Tools/make_props.py sinh, tokyo_import.py nhap vao /Game/Tokyo/Facade).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoFacadeDetail.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

UCLASS()
class TOKYOTRIP_API ATokyoFacadeDetail : public AActor
{
	GENERATED_BODY()

public:
	ATokyoFacadeDetail();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

	/** Duong dan file chi tiet mat tien, tinh tu thu muc Content. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo")
	FString FacadeFile = TEXT("MapData/shibuya_facade.json");

	/** Mesh cua tung loai mo-dun, dung thu tu mang "modules" trong file (tokyo_import.py gan). Bo trong thi
	 *  tim theo ten o /Game/Tokyo/Facade/<ten>/<ten>. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	TArray<TSoftObjectPtr<UStaticMesh>> ModuleMeshes;

	/** Phep quay/doi xung/ty le dua mesh glb (truc glTF) ve truc the gioi; tokyo_import.py dat giong cac o ban do. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float MeshYaw = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float MeshMirrorY = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Meshes")
	float MeshScale = 1.f;

	/** Nhan khoang cat (cm) ghi trong file. ApplyQuality dat lai theo muc do hoa (phim G). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Performance", meta = (ClampMin = "0.1", ClampMax = "4.0"))
	float CullDistanceScale = 1.f;

	/** Mo-dun co khoang cat file nho hon nguong nay (cm) la chi tiet nho: tat do bong o muc do hoa thap. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Performance")
	float SmallDetailCullDistance = 20000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Performance")
	bool bSmallDetailShadows = true;

	/** Dung lai toan bo (goi tu tokyo_import.py hoac nut trong Details). */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Tokyo")
	void Rebuild();

	/** Dat khoang cat va do bong theo muc do hoa 0..4 (TokyoGraphics goi khi doi muc). */
	void ApplyQuality(int32 Level);

	int32 NumInstances() const { return InstanceCount; }

private:
	void ClearBuilt();
	void ApplyCulling();
	UStaticMesh* ResolveMesh(int32 Index, const FString& Name) const;
	FTransform ModuleInstance(const FVector& Location, float Yaw, const FVector& Scale) const;

	UPROPERTY(VisibleAnywhere, Category = "Tokyo") TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;

	/** Khoang cat goc (cm) cua tung phan trong Parts. */
	TArray<float> PartCull;
	int32 InstanceCount = 0;
};
