// Ngay dem theo duong mat troi that cua Tokyo (vi do 35,66 B), don vi anh sang vat ly (mat troi ~110.000 lux).
// Dieu khien MOT DirectionalLight duy nhat cua level: ban ngay la mat troi, ban dem la mat trang (chuyen huong
// luc cuong do bang 0 nen khong giat), nho vay khong con canh bao "Multiple directional lights are competing".
// Them: preset gio (Ngay, Chieu vang, Gio xanh, Dem), thoi tiet (quang, may, mua, mua giong), do uot mat duong,
// mua quanh camera, suong mu, anh sang o nhiem do thi ve dem, phoi sang/bloom/can bang trang theo gio, va day cac
// thong so vao Material Parameter Collection MPC_TokyoTime (Night, Hour, Clock, Wetness, Rain, Season, Wind).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TokyoDayNight.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class APostProcessVolume;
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

/** Thoi diem dung san. Custom = dung dung gio trong Hour (hoac gio trong file luu). */
UENUM(BlueprintType)
enum class ETokyoTimePreset : uint8
{
	Custom,
	Day,
	GoldenHour,
	BlueHour,
	Night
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

	/** Gio trong ngay (0..24), gio Tokyo. Chi dung khi StartPreset = Custom. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "0", ClampMax = "24"))
	float Hour = 13.f;

	/** Thoi diem luc bat dau choi (va xem truoc trong editor). Mac dinh ban ngay nhu anh chup Shibuya that. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	ETokyoTimePreset StartPreset = ETokyoTimePreset::Day;

	/** Cu (ban truoc): bat len thi bat dau o gio xanh, bo qua StartPreset. Level moi do tokyo_import.py tao de tat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	bool bStartAtBlueHour = false;

	/** Gio cua preset Ngay. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "6", ClampMax = "18"))
	float DayHour = 10.5f;

	/** Preset Chieu vang: buoi chieu luc mat troi con cao bay nhieu do. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "0", ClampMax = "20"))
	float GoldenHourSunElevation = 6.f;

	/** Preset Gio xanh: mat troi duoi chan troi bay nhieu do (am). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "-12", ClampMax = "6"))
	float BlueHourSunElevation = -3.5f;

	/** Gio cua preset Dem. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time", meta = (ClampMin = "0", ClampMax = "24"))
	float NightHour = 21.5f;

	/** So phut trong game troi qua moi giay that (0,1 = mot gio game dai 10 phut). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float GameMinutesPerSecond = 0.1f;

	/** Ngay trong nam cho duong mat troi; -1 = hom nay. Mac dinh 200 (19/7): nang he gat, bong ngan nhung dam. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	int32 DayOfYear = 200;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float Latitude = 35.6595f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	float Longitude = 139.7005f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Time")
	TSoftObjectPtr<UMaterialParameterCollection> TimeCollection;

	/** Do roi mat troi ngoai khi quyen (lux). SkyAtmosphere tu tru phan bi khi quyen hap thu: tren mat dat
	 *  con khoang 90.000 - 100.000 lux luc trua, dung nhu do bang luxmeter. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	float SunLux = 110000.f;

	/** Trang tron: 0,1 - 0,3 lux. Ban dem cung DirectionalLight do chuyen sang huong mat trang voi do sang nay. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	float MoonLux = 0.3f;

	/** Mau anh trang nhu mat nguoi cam nhan trong dem (hoi xanh). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	FLinearColor MoonColor = FLinearColor(0.62f, 0.72f, 1.f);

	/** Do cao cua trang tren bau troi (do), o phia doi dien mat troi. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light", meta = (ClampMin = "5", ClampMax = "85"))
	float MoonElevation = 40.f;

	/** Do cao mat troi (do) luc doi den sang huong mat trang. Mat troi tat dan trong 3 do phia tren,
	 *  trang sang dan trong 3 do phia duoi. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light", meta = (ClampMin = "-18", ClampMax = "-6"))
	float MoonSwitchElevation = -12.f;

	/** Bu phoi sang (EV) ban ngay va ban dem: dem toi hon mot chut de giu khong khi dem, den neon noi bat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float DayExposureBias = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float NightExposureBias = -0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float IndoorExposureBias = 0.f;

	/** Khoang phoi sang tu dong (EV100) ban ngay: may anh khong "lam sang" bong ram qua muc nhu mat nguoi. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float DayMinEV100 = 9.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float DayMaxEV100 = 15.5f;

	/** Ban dem: khong cho may anh keo hem toi len thanh "ban ngay xam" (loi hay gap nhat cua canh dem game). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float NightMinEV100 = 4.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float NightMaxEV100 = 11.f;

	/** Trong nha (noi that thap hon mat duong): den phong 300 - 500 lux. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float IndoorMinEV100 = 4.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float IndoorMaxEV100 = 12.f;

	/** Bloom: ban ngay rat nhe (nhu ong kinh that), ban dem manh hon quanh bien hieu va man hinh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float DayBloom = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float NightBloom = 0.7f;

	/** Hat nhieu cam bien ban ngay / ban dem (ISO cao hon ve dem). 0 = tat. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera", meta = (ClampMin = "0", ClampMax = "1"))
	float DayGrain = 0.1f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera", meta = (ClampMin = "0", ClampMax = "1"))
	float NightGrain = 0.22f;

	/** Can bang trang (K): ban dem may anh hoi bu den duong/den shop am mau. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float DayWhiteTemp = 6500.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Camera")
	float NightWhiteTemp = 5800.f;

	/** Anh sang o nhiem do thi trong suong ve dem (nit): bau troi Tokyo khong bao gio den han. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Light")
	FLinearColor LightPollution = FLinearColor(0.05f, 0.042f, 0.036f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather")
	ETokyoWeather Weather = ETokyoWeather::Clear;

	/** Do uot mat duong luc bat dau (0 kho nhu anh chup ban ngay, 0,35 vua tanh mua: duong bong, vung nuoc nho). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tokyo|Weather", meta = (ClampMin = "0", ClampMax = "1"))
	float InitialWetness = 0.f;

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

	static ATokyoDayNight* Get(const UObject* WorldContext);
	static FString WeatherName(ETokyoWeather InWeather);
	static FString PresetName(ETokyoTimePreset InPreset);

	float GetHour() const { return Hour; }
	int32 GetDay() const { return Day; }
	float GetNight() const { return Night; }
	float GetSunElevation() const { return SunElevation; }
	/** Dong ho cho vat lieu (giay, quay vong 640 s: khop chu ky man hinh 8 s x 16 khung va den giao thong 40 s). */
	float GetClock() const { return Clock; }
	float GetWetness() const { return Wetness; }
	float GetRain() const { return RainNow; }
	bool IsIndoor() const { return bIndoor; }
	bool IsMoonLight() const { return bMoonMode; }
	ETokyoWeather GetWeather() const { return Weather; }
	/** Preset dung luc bat dau (tinh ca co cu bStartAtBlueHour). */
	ETokyoTimePreset GetStartPreset() const;
	/** true = luon mo man o preset; false = choi tiep gio trong file luu. */
	bool StartsAtPreset() const { return GetStartPreset() != ETokyoTimePreset::Custom; }
	FString GetClockText() const;
	void SetHour(float NewHour);
	void AddHours(float Hours);
	void SetDay(int32 NewDay) { Day = FMath::Max(1, NewDay); }
	void SetIndoor(bool bNewIndoor);

	/** Nhay toi thoi diem cua preset (Custom: giu nguyen gio). */
	UFUNCTION(BlueprintCallable, Category = "Tokyo|Time")
	void ApplyPreset(ETokyoTimePreset InPreset);

	/** Doi sang preset tiep theo (Ngay -> Chieu vang -> Gio xanh -> Dem, phim N); tra ve ten de hien thong bao. */
	UFUNCTION(BlueprintCallable, Category = "Tokyo|Time")
	FString CyclePreset();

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
	void PrepareSunLight();
	void HideLegacyLights();
	void SunAt(float InHour, double& OutAltRad, double& OutAzRad) const;
	float SolveAfternoonElevation(float ElevationDeg) const;
	float HourForPreset(ETokyoTimePreset InPreset) const;
	int32 DayNumber() const;
	void UpdateSky();
	void UpdateSunLight();
	void UpdateCamera();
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
	ETokyoTimePreset LastPreset = ETokyoTimePreset::Custom;
	float Night = 0.f;
	float NightSun = 0.f;
	float SunElevation = 30.f;
	double SunAltRad = 0.5;
	double SunAzRad = 3.14;
	bool bMoonMode = false;
	bool bWarnedExtraLights = false;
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
	FVector RainBoundsOrigin = FVector::ZeroVector;
	FVector RainBoundsExtent = FVector(100.f);
};
