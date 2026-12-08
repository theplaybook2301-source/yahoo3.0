// Ngay dem theo duong mat troi that cua Tokyo (vi do 35,66 B). Xoay DirectionalLight cua level,
// cap nhat Material Parameter Collection "Night" cho cua so va bien hieu sang ve dem.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoDayNight.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class UDirectionalLightComponent;
class UMaterialParameterCollection;

UCLASS()
class TOKYOTRIP_API ATokyoDayNight : public AActor
{
	GENERATED_BODY()

public:
	ATokyoDayNight();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Gio trong ngay (0..24), gio Tokyo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "0", ClampMax = "24"))
	float Hour = 9.5f;

	/** So phut trong game troi qua moi giay that (1 = mot ngay dai 24 phut). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float GameMinutesPerSecond = 1.f;

	/** Ngay trong nam cho duong mat troi; -1 = hom nay. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	int32 DayOfYear = -1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float Latitude = 35.6595f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float Longitude = 139.7005f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	TSoftObjectPtr<UMaterialParameterCollection> TimeCollection;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Time")
	TObjectPtr<UDirectionalLightComponent> MoonLight;

	static ATokyoDayNight* Get(const UObject* WorldContext);

	float GetHour() const { return Hour; }
	int32 GetDay() const { return Day; }
	float GetNight() const { return Night; }
	float GetSunElevation() const { return SunElevation; }
	FString GetClockText() const;
	void SetHour(float NewHour);
	void AddHours(float Hours);
	void SetDay(int32 NewDay) { Day = FMath::Max(1, NewDay); }
	void SetIndoor(bool bNewIndoor);

private:
	void FindSceneActors();
	void UpdateSky();

	UPROPERTY(VisibleAnywhere, Category = "Tokyo|Time")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> Collection;

	TWeakObjectPtr<ADirectionalLight> Sun;
	TWeakObjectPtr<AExponentialHeightFog> Fog;
	TArray<TWeakObjectPtr<AActor>> Clouds;
	float Night = 0.f;
	float SunElevation = 30.f;
	int32 Day = 1;
	bool bIndoor = false;
};
