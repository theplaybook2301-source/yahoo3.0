#include "TokyoGraphics.h"
#include "TokyoTrip.h"
#include "TokyoFacadeDetail.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "UObject/UnrealType.h"
#include "EngineUtils.h"

namespace
{
	// Do phan giai ve (chieu cao, pixel) ma moi muc nham toi; TSR phong len do phan giai man hinh.
	// Vi du man hinh 1440p: Thap 50%, Trung binh 62%, Cao 75%, Rat cao 100%, Dien anh 100%.
	const float TargetRenderHeight[TokyoGraphics::NumLevels] = { 720.f, 900.f, 1080.f, 1440.f, 2160.f };
	const float MinScreenPercent[TokyoGraphics::NumLevels] = { 50.f, 50.f, 50.f, 58.f, 67.f };

	// Chat luong Lumen trong PostProcessVolume theo muc. Thap/Trung binh: Scalability cua Unreal tat Lumen,
	// nen de gia tri trung tinh. Rat cao/Dien anh: phan chieu dung hit lighting (anh bien hieu tren kinh that hon).
	struct FLumenLook
	{
		float FinalGatherQuality;
		float ReflectionQuality;
		float SceneLightingQuality;
		float SceneDetail;
		float MaxRoughnessToTraceReflections;
		bool bHitLightingReflections;
	};
	const FLumenLook LumenLooks[TokyoGraphics::NumLevels] = {
		{ 1.0f, 1.0f, 1.0f, 1.0f, 0.30f, false },
		{ 1.0f, 1.0f, 1.0f, 1.0f, 0.30f, false },
		{ 1.0f, 1.0f, 1.0f, 1.0f, 0.35f, false },
		{ 1.5f, 1.5f, 1.0f, 1.0f, 0.45f, true },
		{ 2.0f, 2.0f, 2.0f, 1.5f, 0.55f, true },
	};

	UGameUserSettings* Settings()
	{
		return GEngine ? UGameUserSettings::GetGameUserSettings() : nullptr;
	}

	// Cac truong Lumen cua FPostProcessSettings thay doi qua cac ban UE: dat theo ten qua reflection de khong loi
	// bien dich; truong nao khong co thi bo qua va ghi log mot lan.
	void MissingField(const TCHAR* Field)
	{
		static TSet<FString> Logged;
		const FString Key(Field);
		if (!Logged.Contains(Key))
		{
			Logged.Add(Key);
			UE_LOG(LogTokyo, Log, TEXT("Ban Unreal nay khong co Post Process '%s': bo qua."), Field);
		}
	}

	bool SetOverride(FPostProcessSettings& St, const TCHAR* Field)
	{
		const FString Name = FString(TEXT("bOverride_")) + Field;
		FBoolProperty* B = FindFProperty<FBoolProperty>(FPostProcessSettings::StaticStruct(), FName(*Name));
		if (!B)
		{
			return false;
		}
		B->SetPropertyValue_InContainer(&St, true);
		return true;
	}

	void SetPPFloat(FPostProcessSettings& St, const TCHAR* Field, float Value)
	{
		FNumericProperty* P = FindFProperty<FNumericProperty>(FPostProcessSettings::StaticStruct(), FName(Field));
		if (!P || !P->IsFloatingPoint() || !SetOverride(St, Field))
		{
			MissingField(Field);
			return;
		}
		P->SetFloatingPointPropertyValue(P->ContainerPtrToValuePtr<void>(&St), static_cast<double>(Value));
	}

	void SetPPEnum(FPostProcessSettings& St, const TCHAR* Field, std::initializer_list<const TCHAR*> ValueNames)
	{
		FProperty* P = FindFProperty<FProperty>(FPostProcessSettings::StaticStruct(), FName(Field));
		UEnum* Enum = nullptr;
		FNumericProperty* Num = nullptr;
		if (FEnumProperty* EP = CastField<FEnumProperty>(P))
		{
			Enum = EP->GetEnum();
			Num = EP->GetUnderlyingProperty();
		}
		else if (FByteProperty* BP = CastField<FByteProperty>(P))
		{
			Enum = BP->Enum;
			Num = BP;
		}
		if (!Enum || !Num)
		{
			MissingField(Field);
			return;
		}
		for (const TCHAR* ValueName : ValueNames)
		{
			const int64 V = Enum->GetValueByNameString(ValueName);
			if (V != INDEX_NONE && SetOverride(St, Field))
			{
				Num->SetIntPropertyValue(P->ContainerPtrToValuePtr<void>(&St), V);
				return;
			}
		}
		MissingField(Field);
	}

	APostProcessVolume* FindGlobalPost(UWorld* World)
	{
		if (!World)
		{
			return nullptr;
		}
		for (TActorIterator<APostProcessVolume> It(World); It; ++It)
		{
			if (It->bUnbound)
			{
				return *It;
			}
		}
		return nullptr;
	}
}

namespace TokyoGraphics
{
	FString LevelName(int32 Level)
	{
		switch (FMath::Clamp(Level, 0, NumLevels - 1))
		{
		case 0:  return TEXT("Thấp (Low)");
		case 1:  return TEXT("Trung bình (Medium)");
		case 2:  return TEXT("Cao (High)");
		case 3:  return TEXT("Rất cao (Epic)");
		default: return TEXT("Điện ảnh (Cinematic)");
		}
	}

	int32 GetLevel()
	{
		UGameUserSettings* S = Settings();
		if (!S)
		{
			return 3;
		}
		const int32 Overall = S->GetOverallScalabilityLevel();
		return FMath::Clamp(Overall >= 0 ? Overall : S->GetGlobalIlluminationQuality(), 0, NumLevels - 1);
	}

	void SetLevel(UWorld* World, int32 Level)
	{
		Level = FMath::Clamp(Level, 0, NumLevels - 1);
		if (UGameUserSettings* S = Settings())
		{
			S->SetOverallScalabilityLevel(Level);
			// Chi ap dung phan khong lien quan do phan giai cua so (khong doi che do toan man hinh, khong doi kich
			// thuoc cua so PIE), roi luu vao GameUserSettings.ini.
			S->ApplyNonResolutionSettings();
			S->SaveSettings();
		}
		ApplyProjectExtras(World);
		UE_LOG(LogTokyo, Log, TEXT("Chat luong do hoa: %s"), *LevelName(Level));
	}

	int32 CycleLevel(UWorld* World)
	{
		const int32 Next = (GetLevel() + 1) % NumLevels;
		SetLevel(World, Next);
		return Next;
	}

	bool InitOnStart(UWorld* World)
	{
		bool bDetected = false;
		UGameUserSettings* S = Settings();
		// Chi tu do o ban game: trong editor, Scalability dung chung voi cua so editor nen de nguoi dung tu chon.
		if (S && !GIsEditor && S->GetLastGPUBenchmarkResult() < 0.f)
		{
			S->RunHardwareBenchmark();
			S->ApplyHardwareBenchmarkResults();
			// Benchmark co the cho moi nhom mot muc khac nhau: gom ve mot muc theo nhom GI de phim G de hieu.
			const int32 Level = FMath::Clamp(S->GetOverallScalabilityLevel() >= 0 ? S->GetOverallScalabilityLevel()
				: S->GetGlobalIlluminationQuality(), 0, NumLevels - 1);
			UE_LOG(LogTokyo, Log, TEXT("Benchmark phan cung: CPU %.0f, GPU %.0f -> %s"),
				S->GetLastCPUBenchmarkResult(), S->GetLastGPUBenchmarkResult(), *LevelName(Level));
			SetLevel(World, Level);
			bDetected = true;
		}
		else
		{
			ApplyProjectExtras(World);
		}
		return bDetected;
	}

	void ApplyProjectExtras(UWorld* World)
	{
		const int32 Level = GetLevel();

		// Do phan giai ve: dat o muc uu tien "game setting" (cao hon Scalability, thap hon dong lenh console),
		// tinh theo chieu cao cua so de man hinh 4K khong bi ve full 4K o muc thap.
		FVector2D ViewSize(1920.0, 1080.0);
		if (GEngine && GEngine->GameViewport)
		{
			FVector2D Size;
			GEngine->GameViewport->GetViewportSize(Size);
			if (Size.Y >= 1.0)
			{
				ViewSize = Size;
			}
		}
		const float Percent = FMath::Clamp(TargetRenderHeight[Level] / static_cast<float>(ViewSize.Y) * 100.f,
			MinScreenPercent[Level], 100.f);
		if (IConsoleVariable* CV = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage")))
		{
			CV->Set(Percent, ECVF_SetByGameSetting);
		}

		// Lumen trong PostProcessVolume toan cuc cua level.
		if (APostProcessVolume* P = FindGlobalPost(World))
		{
			const FLumenLook& L = LumenLooks[Level];
			FPostProcessSettings& St = P->Settings;
			SetPPFloat(St, TEXT("LumenFinalGatherQuality"), L.FinalGatherQuality);
			SetPPFloat(St, TEXT("LumenReflectionQuality"), L.ReflectionQuality);
			SetPPFloat(St, TEXT("LumenSceneLightingQuality"), L.SceneLightingQuality);
			SetPPFloat(St, TEXT("LumenSceneDetail"), L.SceneDetail);
			SetPPFloat(St, TEXT("LumenMaxRoughnessToTraceReflections"), L.MaxRoughnessToTraceReflections);
			if (L.bHitLightingReflections)
			{
				SetPPEnum(St, TEXT("LumenRayLightingMode"), { TEXT("HitLightingForReflections"), TEXT("HitLighting") });
			}
			else
			{
				SetPPEnum(St, TEXT("LumenRayLightingMode"), { TEXT("Default") });
			}
		}
		// Chi tiet mat tien (instancing): khoang cat va do bong cua chi tiet nho theo muc
		if (World)
		{
			for (TActorIterator<ATokyoFacadeDetail> It(World); It; ++It)
			{
				It->ApplyQuality(Level);
			}
		}
		UE_LOG(LogTokyo, Log, TEXT("Do hoa %s: ve %.0f%% do phan giai (%.0fx%.0f), TSR phong len."),
			*LevelName(Level), Percent, ViewSize.X, ViewSize.Y);
	}
}
