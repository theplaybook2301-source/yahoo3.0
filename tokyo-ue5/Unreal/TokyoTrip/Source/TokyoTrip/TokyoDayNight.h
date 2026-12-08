// Ngay dem theo duong mat troi that cua Tokyo (vi do 35,66 B), don vi anh sang vat ly (mat troi ~85.000 lux).
// Xoay DirectionalLight cua level, dieu khien thoi tiet (quang, may, mua, mua giong), do uot mat duong,
// mua quanh camera, suong mu, anh sang o nhiem do thi ve dem, phoi sang theo gio, va day cac thong so
// vao Material Parameter Collection MPC_TokyoTime (Night, Hour, Clock, Wetness, Rain, Season, Wind).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoDayNight.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class APostProcessVolume;
class UDirectionalLightComponent;
class UMaterialParameterCollection;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ETokyoWeather : uint8
{
	Clear,
	Cloudy,
	Rain,
	Storm
};

UCLASS()
class TOKYOTRIP_API ATokyoDayNight : public AActor
{
	GENERATED_BODY()

public:
	ATokyoDayNight();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual bool ShouldTickIfViewportsOnly() const override { return true; }

	/** Gio trong ngay (0..24), gio Tokyo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "0", ClampMax = "24"))
	float Hour = 16.75f;

	/** Bat dau o "gio xanh" (mat troi duoi chan troi BlueHourSunElevation do) cua ngay dang chon, bo qua Hour. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	bool bStartAtBlueHour = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "-12", ClampMax = "6"))
	float BlueHourSunElevation = -3.5f;

	/** So phut trong game troi qua moi giay that (0,1 = mot gio game dai 10 phut). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float GameMinutesPerSecond = 0.1f;

	/** Ngay trong nam cho duong mat troi; -1 = hom nay. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	int32 DayOfYear = -1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float Latitude = 35.6595f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float Longitude = 139.7005f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	TSoftObjectPtr<UMaterialParameterCollection> TimeCollection;

	/** Do roi cua mat troi khi troi quang (lux). Ngoai doi: 70.000 - 120.000. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	float SunLux = 85000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	float MoonLux = 0.3f;

	/** Bu phoi sang (EV) ban ngay va ban dem: dem toi hon mot chut de giu khong khi dem, den neon noi bat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	float DayExposureBias = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	float NightExposureBias = -1.0f;

	/** Anh sang o nhiem do thi trong suong ve dem (nit): bau troi Tokyo khong bao gio den han. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	FLinearColor LightPollution = FLinearColor(0.05f, 0.042f, 0.036f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather")
	ETokyoWeather Weather = ETokyoWeather::Clear;

	/** Do uot mat duong luc bat dau (0 kho, 0,35 vua tanh mua: duong bong, vung nuoc nho). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather", meta = (ClampMin = "0", ClampMax = "1"))
	float InitialWetness = 0.35f;

	/** Mua thu cua la cay (0 xanh mua he, 1 vang/do cuoi thu); -1 = tinh theo ngay trong nam. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather", meta = (ClampMin = "-1", ClampMax = "1"))
	float Season = 0.9f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather")
	float BaseWind = 0.35f;

	/** Ong tru mua quanh camera (RainCylinder) va vat lieu M_TokyoRain, do tokyo_import.py gan. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather")
	TSoftObjectPtr<UStaticMesh> RainMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather")
	TSoftObjectPtr<UMaterialInterface> RainMaterial;

	/** Toc do roi cua giot mua (cm/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather")
	float RainDropSpeed = 900.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Tokyo|Time")
	TObjectPtr<UDirectionalLightComponent> MoonLight;

	static ATokyoDayNight* Get(const UObject* WorldContext);
	static FString WeatherName(ETokyoWeather InWeather);

	float GetHour() const { return Hour; }
	int32 GetDay() const { return Day; }
	float GetNight() const { return Night; }
	float GetSunElevation() const { return SunElevation; }
	/** Dong ho cho vat lieu (giay, quay vong 640 s: khop chu ky man hinh 8 s x 16 khung va den giao thong 40 s). */
	float GetClock() const { return Clock; }
	float GetWetness() const { return Wetness; }
	float GetRain() const { return RainNow; }
	bool IsIndoor() const { return bIndoor; }
	ETokyoWeather GetWeather() const { return Weather; }
	FString GetClockText() const;
	void SetHour(float NewHour);
	void AddHours(float Hours);
	void SetDay(int32 NewDay) { Day = FMath::Max(1, NewDay); }
	void SetIndoor(bool bNewIndoor);

	UFUNCTION(BlueprintCallable, Category = "Tokyo|Weather")
	void SetWeather(ETokyoWeather NewWeather, bool bInstant = false);

	/** Doi sang kieu thoi tiet tiep theo (phim R); tra ve ten de hien thong bao. */
	UFUNCTION(BlueprintCallable, Category = "Tokyo|Weather")
	FString CycleWeather();

private:
	struct FWeatherLook
	{
		float FogMul;
		float SunMul;
		float Overcast;
		float Rain;
		float Wind;
	};
	static FWeatherLook LookFor(ETokyoWeather InWeather);

	void FindSceneActors();
	void SunAt(float InHour, double& OutAltRad, double& OutAzRad) const;
	float SolveBlueHour() const;
	int32 DayNumber() const;
	void UpdateSky();
	void UpdateWeather(float DeltaSeconds, bool bInstant);
	void BuildRain();
	void UpdateRain();
	void PushParameters();

	UPROPERTY(VisibleAnywhere, Category = "Tokyo|Time")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> Collection;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> RainLayers;

	TWeakObjectPtr<ADirectionalLight> Sun;
	TWeakObjectPtr<AExponentialHeightFog> Fog;
	TWeakObjectPtr<APostProcessVolume> Post;
	TArray<TWeakObjectPtr<AActor>> Clouds;
	float Night = 0.f;
	float NightSun = 0.f;
	float SunElevation = 30.f;
	int32 Day = 1;
	bool bIndoor = false;
	float Clock = 0.f;
	float Wetness = 0.f;
	float RainNow = 0.f;
	float FogMul = 1.f;
	float SunMul = 1.f;
	float Overcast = 0.f;
	float WindNow = 0.35f;
	float BaseFogDensity = -1.f;
	float BaseFogExtinction = -1.f;
	float LastBias = 1000.f;
	FVector RainBoundsOrigin = FVector::ZeroVector;
	FVector RainBoundsExtent = FVector(100.f);
};
