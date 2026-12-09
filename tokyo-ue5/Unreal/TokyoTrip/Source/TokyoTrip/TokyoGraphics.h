// Chat luong do hoa 5 muc: Thap, Trung binh, Cao, Rat cao, Dien anh = Scalability 0..4 cua Unreal (Low, Medium,
// High, Epic, Cinematic) cong thong so rieng cua du an: do phan giai ve truoc khi TSR phong len (theo chieu cao man
// hinh) va chat luong Lumen trong PostProcessVolume. Lan dau chay ban game (khong phai editor) tu do phan cung bang
// benchmark cua Unreal de chon muc, khong doan truoc card do hoa. Muc da chon luu trong GameUserSettings.ini.
#pragma once

#include "CoreMinimal.h"

class UWorld;

namespace TokyoGraphics
{
	constexpr int32 NumLevels = 5;

	/** Ten muc chat luong (tieng Viet va ten trong Unreal). */
	FString LevelName(int32 Level);

	/** Muc dang dung (0..4). Neu tung nhom Scalability bi chinh rieng thi lay theo nhom Global Illumination. */
	int32 GetLevel();

	/** Ap dung muc chat luong cho ca game va luu lai. */
	void SetLevel(UWorld* World, int32 Level);

	/** Muc tiep theo (Thap -> ... -> Dien anh -> Thap); tra ve muc moi. Phim G. */
	int32 CycleLevel(UWorld* World);

	/** Goi luc bat dau. Lan dau chay ban game thi chay benchmark de tu chon muc (tra ve true), sau do luon ap
	 *  dung thong so rieng cua du an cho muc hien tai. */
	bool InitOnStart(UWorld* World);

	/** Ap dung lai thong so rieng cua du an (do phan giai, Lumen) cho muc hien tai. */
	void ApplyProjectExtras(UWorld* World);
}
