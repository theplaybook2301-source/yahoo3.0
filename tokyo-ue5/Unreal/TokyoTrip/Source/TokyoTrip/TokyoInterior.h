// Noi that dung ngay khi bam E o cua: phong duoc dat ngay ben duoi toa nha, sau 1 km, nen pho ben tren
// khong bi do. Cung mot nha (cung seed) luon ra cung mot phong. 11 kieu phong, nha cao co thang may.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoData.h"
#include "TokyoUsable.h"
#include "TokyoInterior.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UPrimitiveComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UInstancedStaticMeshComponent;

UCLASS()
class TOKYOTRIP_API ATokyoInterior : public AActor, public ITokyoUsable
{
	GENERATED_BODY()

public:
	ATokyoInterior();

	/** Do sau cua phong so voi mat pho (cm). */
	static constexpr float Depth = 100000.f;

	void Build(const FTokyoDoor& InDoor, int32 InFloor);
	FTransform GetEntryTransform() const;
	ETokyoPlace GetPlace() const { return Place; }
	const FString& GetRoomName() const { return RoomName; }

	virtual bool GetUse(const FHitResult& Hit, FTokyoUse& OutUse) const override;
	virtual void DoUse(ATokyoPlayerController* PC, const FTokyoUse& Use) override;

	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> CylinderMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> SphereMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> ConeMesh;

private:
	UMaterialInterface* Mat(const FLinearColor& Color, float Rough, float Metal, const FLinearColor& Glow);
	UStaticMeshComponent* Part(UStaticMesh* Mesh, const FVector& Center, const FVector& Size, const FLinearColor& Color,
		float Rough = 0.7f, float Metal = 0.f, const FLinearColor& Glow = FLinearColor::Black, float Yaw = 0.f);
	UStaticMeshComponent* Box(const FVector& Center, const FVector& Size, const FLinearColor& Color, float Rough = 0.7f,
		float Metal = 0.f, const FLinearColor& Glow = FLinearColor::Black, float Yaw = 0.f);
	UStaticMeshComponent* Deco(const FVector& Center, const FVector& Size, const FLinearColor& Color,
		const FLinearColor& Glow = FLinearColor::Black, float Rough = 0.6f);
	UStaticMeshComponent* Cyl(const FVector& Center, float Diameter, float Height, const FLinearColor& Color,
		float Rough = 0.6f, float Metal = 0.f, const FLinearColor& Glow = FLinearColor::Black);
	UStaticMeshComponent* Ball(const FVector& Center, const FVector& Size, const FLinearColor& Color,
		const FLinearColor& Glow = FLinearColor::Black, float Rough = 0.5f);
	UStaticMeshComponent* Prop(UStaticMesh* Mesh, const FVector& Center, const FVector& Size, const FLinearColor& Color, float MassKg);
	void Lamp(const FVector& Pos, const FLinearColor& Color, float Lumens, float Radius, bool bShadows = false);
	void Use(UPrimitiveComponent* Comp, ETokyoUseKind Kind, int32 Param, const FString& Prompt, const FString& Detail = FString());
	void Shell(const FLinearColor& FloorCol, const FLinearColor& WallCol, const FLinearColor& CeilCol, bool bCeiling = true);
	void Elevator();
	void Window(float X, bool bLeftWall, float Width, float Bottom, float Height);
	UStaticMeshComponent* ShelfRow(FRandomStream& R, float X0, float X1, float Y, float Height, int32 Facing);
	void TableWithChairs(FRandomStream& R, const FVector& Pos, bool bRound, const FLinearColor& Wood, int32 Chairs);
	UStaticMeshComponent* Chair(const FVector& Pos, float Yaw, const FLinearColor& Color, bool bBack = true);
	UStaticMeshComponent* Stool(const FVector& Pos, const FLinearColor& Color, float Height = 70.f);
	void Goods(const FVector& Center, const FVector& Size, int32 Palette);
	void Label(const FVector& Pos, float Yaw, const FString& Text, float Size, const FColor& Color);
	FLinearColor SkyGlow(float Strength) const;

	void BuildKonbini(FRandomStream& R);
	void BuildRestaurant(FRandomStream& R);
	void BuildCafe(FRandomStream& R);
	void BuildIzakaya(FRandomStream& R);
	void BuildKaraoke(FRandomStream& R);
	void BuildShop(FRandomStream& R);
	void BuildBank(FRandomStream& R);
	void BuildShrine(FRandomStream& R);
	void BuildStation(FRandomStream& R);
	void BuildOffice(FRandomStream& R, bool bLobby);
	void BuildHome(FRandomStream& R);

	struct FUsePoint
	{
		TWeakObjectPtr<UPrimitiveComponent> Comp;
		ETokyoUseKind Kind = ETokyoUseKind::None;
		int32 Param = 0;
		FString Prompt;
		FString Detail;
	};

	UPROPERTY(VisibleAnywhere, Category = "Tokyo")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> LocalMats;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> LocalBase;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> GoodsISM;

	TArray<FUsePoint> Uses;
	FTokyoDoor Door;
	int32 Floor = 1;
	ETokyoPlace Place = ETokyoPlace::Home;
	FString RoomName;
	float L = 1000.f; // chieu sau phong (X)
	float W = 800.f;  // chieu ngang (Y)
	float H = 320.f;  // chieu cao
	bool bStreetDoor = true;
	FVector EntryLocal = FVector(150.f, 0.f, 100.f);
	float EntryYaw = 0.f;
	float ElevatorY = 0.f;
	float Night = 0.f;
};
