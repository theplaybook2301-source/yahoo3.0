#include "TokyoHUD.h"
#include "TokyoTrip.h"
#include "TokyoPlayerController.h"
#include "TokyoCharacter.h"
#include "TokyoCar.h"
#include "TokyoCity.h"
#include "TokyoDayNight.h"
#include "TokyoInterior.h"
#include "TravelComponent.h"
#include "TokyoData.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "CanvasItem.h"
#include "Camera/PlayerCameraManager.h"
#include "UObject/ConstructorHelpers.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Fonts/FontMeasure.h"

namespace
{
	const FLinearColor Gold(1.f, 0.82f, 0.35f);
	const FLinearColor Soft(0.78f, 0.82f, 0.9f);
	const FLinearColor Dim(0.55f, 0.58f, 0.65f);
	const FLinearColor Good(0.45f, 0.95f, 0.55f);
	const FLinearColor Bad(1.f, 0.45f, 0.4f);
	const FLinearColor StampRed(0.85f, 0.12f, 0.1f);

	FLinearColor WithAlpha(FLinearColor C, float A)
	{
		C.A *= A;
		return C;
	}
}

ATokyoHUD::ATokyoHUD()
{
	static ConstructorHelpers::FObjectFinder<UFont> RobotoFinder(TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	if (RobotoFinder.Succeeded())
	{
		UIFont = RobotoFinder.Object;
	}
}

// ---------------------------------------------------------------------------------------------
// Cong cu ve
// ---------------------------------------------------------------------------------------------

FSlateFontInfo ATokyoHUD::Font(float Size, bool bBold) const
{
	const UObject* FontObject = UIFont ? static_cast<const UObject*>(UIFont.Get()) : static_cast<const UObject*>(GEngine->GetMediumFont());
	return FSlateFontInfo(FontObject, FMath::Max(6.f, Size * U), bBold ? FName(TEXT("Bold")) : FName(TEXT("Regular")));
}

FVector2D ATokyoHUD::Measure(const FString& Str, const FSlateFontInfo& InFont) const
{
	if (FSlateApplication::IsInitialized() && FSlateApplication::Get().GetRenderer())
	{
		const TSharedRef<FSlateFontMeasure> Measurer = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
		const FVector2D Size = Measurer->Measure(Str, InFont, 1.f);
		return Size;
	}
	return FVector2D(Str.Len() * InFont.Size * 0.62f, InFont.Size * 1.35f);
}

FVector2D ATokyoHUD::Text(const FString& Str, float X, float Y, float Size, const FLinearColor& Color, bool bBold,
	float AlignX, bool bShadow)
{
	if (Str.IsEmpty() || !Canvas)
	{
		return FVector2D::ZeroVector;
	}
	const FSlateFontInfo F = Font(Size, bBold);
	const FVector2D Dim2 = Measure(Str, F);
	FCanvasTextItem Item(FVector2D(FMath::RoundToFloat(X - Dim2.X * AlignX), FMath::RoundToFloat(Y)), FText::FromString(Str), F, Color);
	if (bShadow)
	{
		Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.85f * Color.A), FVector2D(1.5f, 1.5f) * U);
	}
	Canvas->DrawItem(Item);
	return Dim2;
}

TArray<FString> ATokyoHUD::Wrap(const FString& Str, const FSlateFontInfo& InFont, float MaxWidth) const
{
	TArray<FString> Out;
	TArray<FString> Paragraphs;
	Str.ParseIntoArray(Paragraphs, TEXT("\n"), false);
	for (const FString& Para : Paragraphs)
	{
		if (Para.IsEmpty())
		{
			Out.Add(FString());
			continue;
		}
		TArray<FString> Words;
		Para.ParseIntoArray(Words, TEXT(" "), true);
		FString Line;
		for (const FString& Word : Words)
		{
			const FString Try = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word;
			if (!Line.IsEmpty() && Measure(Try, InFont).X > MaxWidth)
			{
				Out.Add(Line);
				Line = Word;
			}
			else
			{
				Line = Try;
			}
		}
		Out.Add(Line);
	}
	return Out;
}

void ATokyoHUD::Panel(float X, float Y, float W, float H, float Alpha)
{
	DrawRect(FLinearColor(0.015f, 0.02f, 0.045f, Alpha), X, Y, W, H);
	DrawRect(FLinearColor(1.f, 0.82f, 0.35f, 0.55f * Alpha), X, Y, W, 2.f * U);
}

void ATokyoHUD::Frame(float X, float Y, float W, float H, const FLinearColor& Color, float Thick)
{
	DrawRect(Color, X, Y, W, Thick);
	DrawRect(Color, X, Y + H - Thick, W, Thick);
	DrawRect(Color, X, Y, Thick, H);
	DrawRect(Color, X + W - Thick, Y, Thick, H);
}

// ---------------------------------------------------------------------------------------------

void ATokyoHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas)
	{
		return;
	}
	SW = Canvas->ClipX;
	SH = Canvas->ClipY;
	U = FMath::Max(0.5f, SH / 1080.f);

	ATokyoPlayerController* PC = Cast<ATokyoPlayerController>(GetOwningPlayerController());
	if (!PC)
	{
		return;
	}

	// Luc chup anh: an het giao dien (chi giu dong ghi cong ban do).
	if (PC->HideHUDFrames > 0)
	{
		DrawCredits();
		return;
	}

	DrawCompass(PC);
	DrawStatus(PC);
	if (PC->IsDriving())
	{
		DrawDriving(PC);
	}
	else
	{
		DrawCrosshair(PC);
	}
	DrawToasts(PC);
	DrawStampBanner(PC);

	if (PC->Karaoke.bActive)
	{
		DrawKaraoke(PC);
	}
	switch (PC->Panel)
	{
	case ETokyoPanel::Journal: DrawJournal(PC); break;
	case ETokyoPanel::Help:    DrawHelp(PC); break;
	case ETokyoPanel::Info:    DrawInfo(PC); break;
	default: break;
	}
	if (PC->Menu.bOpen)
	{
		DrawMenu(PC);
	}
	DrawCredits();

	if (PC->FlashAlpha > 0.f)
	{
		DrawRect(FLinearColor(1.f, 1.f, 1.f, PC->FlashAlpha * 0.85f), 0.f, 0.f, SW, SH);
	}
	if (PC->FadeAlpha > 0.f)
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, FMath::Clamp(PC->FadeAlpha, 0.f, 1.f)), 0.f, 0.f, SW, SH);
	}
}

void ATokyoHUD::DrawCrosshair(ATokyoPlayerController* PC)
{
	if (PC->IsModal() || PC->Panel != ETokyoPanel::None)
	{
		return;
	}
	const float CX = SW * 0.5f;
	const float CY = SH * 0.5f;
	const bool bFocus = PC->FocusUse.IsValid();
	const float Dot = 4.f * U;
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), CX - Dot * 0.5f - U, CY - Dot * 0.5f - U, Dot + 2.f * U, Dot + 2.f * U);
	DrawRect(bFocus ? Gold : FLinearColor(1.f, 1.f, 1.f, 0.85f), CX - Dot * 0.5f, CY - Dot * 0.5f, Dot, Dot);

	if (bFocus)
	{
		const float R = 11.f * U;
		Frame(CX - R, CY - R, 2.f * R, 2.f * R, WithAlpha(Gold, 0.9f), 2.f * U);
		const FString Prompt = FString(TEXT("[E]  ")) + PC->FocusUse.Prompt;
		const FVector2D Dim2 = Measure(Prompt, Font(19.f, true));
		Panel(CX - Dim2.X * 0.5f - 14.f * U, CY + 30.f * U, Dim2.X + 28.f * U, Dim2.Y + 10.f * U, 0.65f);
		Text(Prompt, CX, CY + 35.f * U, 19.f, FLinearColor::White, true, 0.5f);
	}

	const ATokyoCharacter* Walker = PC->GetWalker();
	if (Walker && Walker->IsHolding())
	{
		Text(TEXT("Chuột trái: đặt xuống    Chuột phải: ném"), CX, CY + 80.f * U, 16.f, Soft, false, 0.5f);
	}
}

void ATokyoHUD::DrawStatus(ATokyoPlayerController* PC)
{
	const float X = 22.f * U;
	float Y = 20.f * U;
	const float W = 330.f * U;
	const UTravelComponent* T = PC->Travel;

	TArray<TPair<FString, FString>> Rows;
	if (T)
	{
		Rows.Add({ TEXT("Tiền mặt"), TokyoData::Yen(T->Yen) });
		Rows.Add({ TEXT("Thẻ ngân hàng"), TokyoData::Yen(T->CardYen) });
		if (T->bHasIC)
		{
			Rows.Add({ TEXT("Thẻ IC"), TokyoData::Yen(T->ICYen) });
		}
		Rows.Add({ TEXT("Con dấu"), FString::Printf(TEXT("%d / %d"), T->NumStamps(), UTravelComponent::NumStampSpots) });
		Rows.Add({ TEXT("Nhật ký"), FString::Printf(TEXT("%d / %d"), T->NumDone(), TokyoData::Journal().Num()) });
	}

	const float H = (58.f + 28.f * Rows.Num() + 34.f) * U;
	Panel(X, Y, W, H, 0.6f);
	Y += 8.f * U;

	FString Clock = TEXT("--:--");
	if (const ATokyoDayNight* DN = ATokyoDayNight::Get(this))
	{
		Clock = DN->GetClockText();
		const bool bNight = DN->GetNight() > 0.5f;
		Text(bNight ? TEXT("Đêm") : TEXT("Ngày"), X + W - 14.f * U, Y + 8.f * U, 15.f, bNight ? Soft : Gold, false, 1.f);
	}
	Text(Clock, X + 14.f * U, Y, 26.f, FLinearColor::White, true);
	Y += 46.f * U;

	for (const TPair<FString, FString>& Row : Rows)
	{
		Text(Row.Key, X + 14.f * U, Y, 17.f, Dim);
		Text(Row.Value, X + W - 14.f * U, Y, 17.f, FLinearColor::White, true, 1.f);
		Y += 28.f * U;
	}

	FString Where = TEXT("Shibuya, Tokyo");
	if (const ATokyoInterior* In = PC->GetInterior())
	{
		Where = In->GetRoomName();
	}
	else if (PC->IsDriving())
	{
		Where = TEXT("Đang lái xe - Shibuya");
	}
	Text(Where, X + 14.f * U, Y + 2.f * U, 16.f, Gold);

	const ATokyoCharacter* Walker = PC->GetWalker();
	if (Walker && Walker->IsFlashlightOn() && !PC->IsDriving())
	{
		Text(TEXT("Đèn pin: bật (F)"), X + 14.f * U, Y + 32.f * U, 15.f, Soft);
	}
}

void ATokyoHUD::DrawCompass(ATokyoPlayerController* PC)
{
	if (PC->IsIndoors())
	{
		return;
	}
	const float Yaw = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraRotation().Yaw : PC->GetControlRotation().Yaw;
	const float CX = SW * 0.5f;
	const float Half = 320.f * U;
	const float Y = 16.f * U;
	const float H = 34.f * U;
	const float Range = 75.f;
	Panel(CX - Half, Y, 2.f * Half, H, 0.55f);

	auto ToX = [&](float Bearing, bool& bInside) -> float
	{
		const float Delta = FRotator::NormalizeAxis(Bearing - Yaw);
		bInside = FMath::Abs(Delta) <= Range;
		return CX + FMath::Clamp(Delta / Range, -1.f, 1.f) * (Half - 10.f * U);
	};

	// Yaw trong game: 0 = dong, 90 = nam, 180 = tay, -90 = bac.
	static const TCHAR* Names[] = { TEXT("Đ"), TEXT("ĐN"), TEXT("N"), TEXT("TN"), TEXT("T"), TEXT("TB"), TEXT("B"), TEXT("ĐB") };
	for (int32 A = 0; A < 360; A += 15)
	{
		bool bIn = false;
		const float X = ToX(static_cast<float>(A), bIn);
		if (!bIn)
		{
			continue;
		}
		if (A % 45 == 0)
		{
			const bool bMain = A % 90 == 0;
			const FString Label = Names[A / 45];
			Text(Label, X, Y + 5.f * U, bMain ? 19.f : 14.f, Label == TEXT("B") ? Bad : (bMain ? FLinearColor::White : Soft), bMain, 0.5f);
		}
		else
		{
			DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.4f), X - U, Y + H - 10.f * U, 2.f * U, 7.f * U);
		}
	}
	DrawRect(Gold, CX - U, Y + H - 4.f * U, 2.f * U, 8.f * U);

	// Con dau chua lay
	const ATokyoCity* City = ATokyoCity::Get(this);
	const UTravelComponent* T = PC->Travel;
	if (!City || !T)
	{
		return;
	}
	const FVector Me = PC->GetPlayerLocation();
	int32 Nearest = INDEX_NONE;
	float NearestDist = TNumericLimits<float>::Max();
	for (int32 i = 0; i < UTravelComponent::NumStampSpots; ++i)
	{
		FVector Loc;
		if (T->HasStamp(i) || !City->GetStampLocation(i, Loc))
		{
			continue;
		}
		const FVector D = Loc - Me;
		const float Dist = FVector2D(D.X, D.Y).Size() / 100.f;
		const float Bearing = FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X));
		bool bIn = false;
		const float X = ToX(Bearing, bIn);
		const float S = 18.f * U;
		const float MY = Y + H + 6.f * U;
		DrawRect(WithAlpha(StampRed, bIn ? 0.95f : 0.55f), X - S * 0.5f, MY, S, S);
		Text(FString::FromInt(i + 1), X, MY - 1.f * U, 14.f, FLinearColor::White, true, 0.5f, false);
		if (bIn)
		{
			Text(FString::Printf(TEXT("%.0f m"), Dist), X, MY + S + 1.f * U, 13.f, Soft, false, 0.5f);
		}
		if (Dist < NearestDist)
		{
			NearestDist = Dist;
			Nearest = i;
		}
	}
	if (Nearest != INDEX_NONE && TokyoData::StampNames().IsValidIndex(Nearest))
	{
		const FString Hint = FString::Printf(TEXT("Con dấu gần nhất: %s  (%.0f m)"), *TokyoData::StampNames()[Nearest], NearestDist);
		Text(Hint, CX, Y + H + 46.f * U, 15.f, WithAlpha(Soft, 0.9f), false, 0.5f);
	}
}

void ATokyoHUD::DrawToasts(ATokyoPlayerController* PC)
{
	const int32 Count = PC->Toasts.Num();
	const int32 First = FMath::Max(0, Count - 6);
	float Y = SH - 150.f * U;
	for (int32 i = Count - 1; i >= First; --i)
	{
		const FTokyoToast& T = PC->Toasts[i];
		const float A = FMath::Clamp(T.Age / 0.2f, 0.f, 1.f) * FMath::Clamp((7.f - T.Age) / 1.5f, 0.f, 1.f);
		const FSlateFontInfo F = Font(17.f);
		const TArray<FString> Lines = Wrap(T.Text, F, 620.f * U);
		const float LineH = 25.f * U;
		const float H = Lines.Num() * LineH + 10.f * U;
		Y -= H + 6.f * U;
		float MaxW = 0.f;
		for (const FString& L : Lines)
		{
			MaxW = FMath::Max(MaxW, static_cast<float>(Measure(L, F).X));
		}
		DrawRect(FLinearColor(0.01f, 0.015f, 0.03f, 0.62f * A), 22.f * U, Y, MaxW + 24.f * U, H);
		DrawRect(WithAlpha(T.Color, A), 22.f * U, Y, 3.f * U, H);
		for (int32 k = 0; k < Lines.Num(); ++k)
		{
			Text(Lines[k], 36.f * U, Y + 4.f * U + k * LineH, 17.f, WithAlpha(T.Color, A));
		}
	}
}

void ATokyoHUD::DrawMenu(ATokyoPlayerController* PC)
{
	const FTokyoMenuState& M = PC->Menu;
	const int32 N = M.Options.Num();
	const int32 MaxRows = 11;
	const int32 Rows = FMath::Min(N, MaxRows);
	const int32 Start = FMath::Clamp(M.Selected - MaxRows / 2, 0, FMath::Max(0, N - MaxRows));
	const float W = 640.f * U;
	const float RowH = 36.f * U;
	const float H = (70.f + 22.f) * U + Rows * RowH + 64.f * U;
	const float X = SW * 0.5f - W * 0.5f;
	const float Y = SH * 0.5f - H * 0.5f;

	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.35f), 0.f, 0.f, SW, SH);
	Panel(X, Y, W, H, 0.9f);
	Text(M.Title, X + 24.f * U, Y + 18.f * U, 24.f, Gold, true);

	float RY = Y + 70.f * U;
	if (Start > 0)
	{
		Text(TEXT("..."), X + W * 0.5f, RY - 22.f * U, 16.f, Dim, false, 0.5f);
	}
	for (int32 i = Start; i < Start + Rows; ++i)
	{
		const bool bSel = i == M.Selected;
		if (bSel)
		{
			DrawRect(FLinearColor(1.f, 0.82f, 0.35f, 0.22f), X + 12.f * U, RY, W - 24.f * U, RowH - 4.f * U);
			DrawRect(Gold, X + 12.f * U, RY, 4.f * U, RowH - 4.f * U);
		}
		Text(M.Options[i], X + 30.f * U, RY + 5.f * U, 19.f, bSel ? FLinearColor::White : Soft, bSel);
		RY += RowH;
	}
	if (Start + Rows < N)
	{
		Text(TEXT("..."), X + W * 0.5f, RY - 8.f * U, 16.f, Dim, false, 0.5f);
	}
	const FString Footer = M.Footer.IsEmpty() ? FString(TEXT("Lăn chuột / mũi tên: chọn     E hoặc chuột trái: đồng ý     Q: thoát")) : M.Footer;
	Text(Footer, X + W * 0.5f, Y + H - 52.f * U, 15.f, Dim, false, 0.5f);
	if (!M.Footer.IsEmpty())
	{
		Text(TEXT("E: đồng ý     Q: thoát"), X + W * 0.5f, Y + H - 30.f * U, 14.f, Dim, false, 0.5f);
	}
}

void ATokyoHUD::DrawInfo(ATokyoPlayerController* PC)
{
	const float W = 780.f * U;
	const FSlateFontInfo F = Font(18.f);
	const TArray<FString> Lines = Wrap(PC->InfoBody, F, W - 60.f * U);
	const float LineH = 27.f * U;
	const float H = 80.f * U + Lines.Num() * LineH + 60.f * U;
	const float X = SW * 0.5f - W * 0.5f;
	const float Y = FMath::Max(20.f * U, SH * 0.5f - H * 0.5f);

	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.4f), 0.f, 0.f, SW, SH);
	Panel(X, Y, W, H, 0.92f);
	Text(PC->InfoTitle, X + 30.f * U, Y + 22.f * U, 25.f, Gold, true);
	float LY = Y + 74.f * U;
	for (const FString& L : Lines)
	{
		Text(L, X + 30.f * U, LY, 18.f, FLinearColor::White);
		LY += LineH;
	}
	Text(TEXT("[E]  Tiếp tục"), X + W - 30.f * U, Y + H - 42.f * U, 17.f, Gold, true, 1.f);
}

void ATokyoHUD::DrawJournal(ATokyoPlayerController* PC)
{
	const UTravelComponent* T = PC->Travel;
	if (!T)
	{
		return;
	}
	const float W = 1000.f * U;
	const float H = 700.f * U;
	const float X = SW * 0.5f - W * 0.5f;
	const float Y = SH * 0.5f - H * 0.5f;
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.35f), 0.f, 0.f, SW, SH);
	Panel(X, Y, W, H, 0.93f);
	Text(TEXT("Nhật ký chuyến đi Tokyo"), X + 30.f * U, Y + 20.f * U, 26.f, Gold, true);
	Text(FString::Printf(TEXT("%d / %d trải nghiệm"), T->NumDone(), TokyoData::Journal().Num()), X + W - 30.f * U, Y + 28.f * U,
		17.f, Soft, false, 1.f);

	// Cot trai: danh sach trai nghiem
	float LY = Y + 80.f * U;
	const float Box = 18.f * U;
	for (const FTokyoJournalEntry& E : TokyoData::Journal())
	{
		const bool bDone = T->IsDone(E.Key);
		Frame(X + 30.f * U, LY + 3.f * U, Box, Box, bDone ? Good : Dim, 2.f * U);
		if (bDone)
		{
			DrawRect(Good, X + 30.f * U + 5.f * U, LY + 8.f * U, Box - 10.f * U, Box - 10.f * U);
		}
		Text(E.Label, X + 62.f * U, LY, 17.f, bDone ? FLinearColor::White : Soft);
		LY += 32.f * U;
	}

	// Cot phai: so dong dau
	const float SX = X + 560.f * U;
	Text(TEXT("Sổ đóng dấu"), SX, Y + 80.f * U, 20.f, Gold, true);
	const float Cell = 120.f * U;
	const TArray<FString>& Names = TokyoData::StampNames();
	for (int32 i = 0; i < UTravelComponent::NumStampSpots; ++i)
	{
		const float CX = SX + (i % 3) * (Cell + 18.f * U);
		const float CY = Y + 120.f * U + (i / 3) * (Cell + 64.f * U);
		DrawRect(FLinearColor(0.95f, 0.92f, 0.84f, 0.95f), CX, CY, Cell, Cell);
		if (T->HasStamp(i))
		{
			Frame(CX + 14.f * U, CY + 14.f * U, Cell - 28.f * U, Cell - 28.f * U, StampRed, 6.f * U);
			Text(FString::FromInt(i + 1), CX + Cell * 0.5f, CY + Cell * 0.5f - 22.f * U, 34.f, StampRed, true, 0.5f, false);
		}
		else
		{
			Text(TEXT("?"), CX + Cell * 0.5f, CY + Cell * 0.5f - 22.f * U, 34.f, FLinearColor(0.6f, 0.58f, 0.52f), true, 0.5f, false);
		}
		const FString Name = Names.IsValidIndex(i) ? Names[i] : FString();
		const TArray<FString> NameLines = Wrap(Name, Font(14.f), Cell + 10.f * U);
		for (int32 k = 0; k < NameLines.Num() && k < 2; ++k)
		{
			Text(NameLines[k], CX + Cell * 0.5f, CY + Cell + 4.f * U + k * 19.f * U, 14.f, Soft, false, 0.5f);
		}
	}

	const float BY = Y + H - 110.f * U;
	Text(FString::Printf(TEXT("Ảnh đã chụp: %d"), T->Photos), SX, BY, 17.f, FLinearColor::White);
	Text(FString::Printf(TEXT("Bưu thiếp đã gửi: %d"), T->PostcardsSent), SX, BY + 28.f * U, 17.f, FLinearColor::White);
	Text(FString::Printf(TEXT("Quẻ omikuji đã rút: %d"), T->Fortunes), SX, BY + 56.f * U, 17.f, FLinearColor::White);
	Text(TEXT("J: đóng"), X + W - 30.f * U, Y + H - 36.f * U, 15.f, Dim, false, 1.f);
}

void ATokyoHUD::DrawHelp(ATokyoPlayerController* PC)
{
	static const TCHAR* Lines[] = {
		TEXT("ĐI BỘ"),
		TEXT("W A S D: đi        Chuột: nhìn        Shift: chạy        Space: nhảy"),
		TEXT("E: tương tác / mở cửa / mua / lên xe        Q: thoát menu"),
		TEXT("Chuột trái: nhấc đồ vật        Chuột phải: ném (ghế, thùng, chậu cây...)"),
		TEXT("F: đèn pin        P: chụp ảnh        T: tua nhanh 1 giờ        R: đổi thời tiết"),
		TEXT("N: ngày / chiều vàng / giờ xanh / đêm        G: chất lượng đồ họa (Thấp → Điện ảnh)"),
		TEXT("Tab / I: túi đồ        J: nhật ký & sổ đóng dấu        H / F1: trợ giúp"),
		TEXT(""),
		TEXT("LÁI XE"),
		TEXT("W / S: ga / phanh, lùi        A / D: lái        Space: phanh tay"),
		TEXT("C: camera trong cabin / phía sau        E: xuống xe (khi gần như dừng)"),
		TEXT(""),
		TEXT("MẸO"),
		TEXT("Mọi tòa nhà đều vào được: đứng trước cửa phát sáng và bấm E."),
		TEXT("Konbini và máy bán nước nhận thẻ IC — mua thẻ ở máy bán vé trong nhà ga."),
		TEXT("La bàn phía trên chỉ hướng 6 con dấu: đứng cạnh bục đóng dấu và bấm E."),
		TEXT("Trò chơi tự lưu mỗi phút và khi thoát."),
	};
	const float W = 960.f * U;
	const float LineH = 30.f * U;
	const float H = 90.f * U + UE_ARRAY_COUNT(Lines) * LineH + 40.f * U;
	const float X = SW * 0.5f - W * 0.5f;
	const float Y = SH * 0.5f - H * 0.5f;
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.35f), 0.f, 0.f, SW, SH);
	Panel(X, Y, W, H, 0.93f);
	Text(TEXT("Hướng dẫn"), X + 30.f * U, Y + 20.f * U, 26.f, Gold, true);
	float LY = Y + 76.f * U;
	for (const TCHAR* L : Lines)
	{
		const FString S(L);
		const bool bHeader = S == TEXT("ĐI BỘ") || S == TEXT("LÁI XE") || S == TEXT("MẸO");
		Text(S, X + 30.f * U, LY, bHeader ? 18.f : 17.f, bHeader ? Gold : FLinearColor::White, bHeader);
		LY += LineH;
	}
	Text(TEXT("H: đóng"), X + W - 30.f * U, Y + H - 40.f * U, 15.f, Dim, false, 1.f);
	(void)PC;
}

void ATokyoHUD::DrawKaraoke(ATokyoPlayerController* PC)
{
	const FTokyoKaraoke& K = PC->Karaoke;
	const TArray<FTokyoSong>& Songs = TokyoData::Songs();
	if (!Songs.IsValidIndex(K.Song))
	{
		return;
	}
	const FTokyoSong& Song = Songs[K.Song];
	const float W = 1000.f * U;
	const float H = 250.f * U;
	const float X = SW * 0.5f - W * 0.5f;
	const float Y = SH - H - 60.f * U;
	Panel(X, Y, W, H, 0.85f);
	Text(FString(TEXT("Karaoke: ")) + Song.Title, X + 24.f * U, Y + 14.f * U, 20.f, Gold, true);
	const int32 Total = FMath::Max(1, K.NoteTimes.Num());
	Text(FString::Printf(TEXT("Trúng %d / %d"), K.Hits, Total), X + W - 24.f * U, Y + 16.f * U, 18.f, FLinearColor::White, true, 1.f);

	// Lan not nhac: not chay tu phai sang trai, bam Space khi cham vach vang.
	const float LaneY = Y + 70.f * U;
	const float LaneH = 50.f * U;
	const float HitX = X + 140.f * U;
	const float Speed = 300.f * U;
	DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.08f), X + 20.f * U, LaneY, W - 40.f * U, LaneH);
	DrawRect(Gold, HitX - 2.f * U, LaneY - 6.f * U, 4.f * U, LaneH + 12.f * U);
	for (int32 i = 0; i < K.NoteTimes.Num(); ++i)
	{
		const float NX = HitX + (K.NoteTimes[i] - K.Time) * Speed;
		if (NX < X + 24.f * U || NX > X + W - 30.f * U)
		{
			continue;
		}
		const uint8 State = K.NoteState.IsValidIndex(i) ? K.NoteState[i] : 0;
		const FLinearColor C = State == 1 ? Good : (State == 2 ? WithAlpha(Bad, 0.5f) : FLinearColor::White);
		const float S = 22.f * U;
		DrawRect(C, NX - S * 0.5f, LaneY + (LaneH - S) * 0.5f, S, S);
	}
	if (K.Feedback > 0.1f)
	{
		Text(TEXT("Chuẩn!"), HitX, LaneY - 34.f * U, 20.f, WithAlpha(Good, K.Feedback), true, 0.5f);
	}
	else if (K.Feedback < -0.1f)
	{
		Text(TEXT("Lệch nhịp"), HitX, LaneY - 34.f * U, 20.f, WithAlpha(Bad, -K.Feedback), true, 0.5f);
	}

	// Loi bai hat
	const float TextY = LaneY + LaneH + 18.f * U;
	if (K.LineStarts.Num() > 0 && K.Time < K.LineStarts[0])
	{
		const float Beat = 60.f / FMath::Max(1.f, Song.Bpm);
		const int32 Left = FMath::CeilToInt((K.LineStarts[0] - K.Time) / Beat);
		Text(FString::Printf(TEXT("Chuẩn bị...  %d"), FMath::Max(1, Left)), SW * 0.5f, TextY, 28.f, Gold, true, 0.5f);
		if (Song.Lines.Num() > 0)
		{
			Text(Song.Lines[0].Lyric, SW * 0.5f, TextY + 48.f * U, 18.f, Dim, false, 0.5f);
		}
	}
	else
	{
		int32 Line = 0;
		for (int32 i = 0; i < K.LineStarts.Num(); ++i)
		{
			if (K.LineStarts[i] <= K.Time + 0.05f)
			{
				Line = i;
			}
		}
		if (Song.Lines.IsValidIndex(Line))
		{
			Text(Song.Lines[Line].Lyric, SW * 0.5f, TextY, 28.f, FLinearColor::White, true, 0.5f);
		}
		if (Song.Lines.IsValidIndex(Line + 1))
		{
			Text(Song.Lines[Line + 1].Lyric, SW * 0.5f, TextY + 48.f * U, 18.f, Dim, false, 0.5f);
		}
	}
	Text(TEXT("Space: bắt nhịp     Q: dừng hát"), X + W - 24.f * U, Y + H - 30.f * U, 14.f, Dim, false, 1.f);
}

void ATokyoHUD::DrawDriving(ATokyoPlayerController* PC)
{
	const ATokyoCar* Car = PC->GetCar();
	if (!Car)
	{
		return;
	}
	const float Kmh = FMath::Abs(Car->GetSpeedKmh());
	const float CX = SW * 0.5f;
	const float Y = SH - 150.f * U;
	Panel(CX - 120.f * U, Y, 240.f * U, 84.f * U, 0.6f);
	Text(FString::Printf(TEXT("%.0f"), Kmh), CX, Y + 4.f * U, 44.f, Kmh > 60.f ? Bad : FLinearColor::White, true, 0.5f);
	Text(TEXT("km/h"), CX, Y + 58.f * U, 14.f, Soft, false, 0.5f);
	if (Kmh > 40.f)
	{
		Text(TEXT("Giới hạn tốc độ trong phố: 40 km/h"), CX, Y - 30.f * U, 16.f, Bad, false, 0.5f);
	}
	Text(Car->IsCabinView() ? TEXT("C: camera phía sau") : TEXT("C: camera trong cabin"), CX + 140.f * U, Y + 20.f * U, 14.f, Dim);
	Text(Kmh < 8.f ? TEXT("E: xuống xe") : TEXT("Dừng xe để xuống"), CX + 140.f * U, Y + 44.f * U, 14.f, Dim);
}

void ATokyoHUD::DrawStampBanner(ATokyoPlayerController* PC)
{
	if (PC->StampBannerTime <= 0.f)
	{
		return;
	}
	const float A = FMath::Clamp(PC->StampBannerTime, 0.f, 1.f);
	const float CX = SW * 0.5f;
	const float Y = SH * 0.24f;
	const float S = 120.f * U;
	DrawRect(FLinearColor(0.95f, 0.92f, 0.84f, 0.92f * A), CX - S * 0.5f, Y, S, S);
	Frame(CX - S * 0.5f + 12.f * U, Y + 12.f * U, S - 24.f * U, S - 24.f * U, WithAlpha(StampRed, A), 7.f * U);
	Text(TEXT("ĐÃ ĐÓNG DẤU"), CX, Y + S + 10.f * U, 26.f, WithAlpha(StampRed, A), true, 0.5f);
	Text(PC->StampBanner, CX, Y + S + 48.f * U, 20.f, WithAlpha(FLinearColor::White, A), false, 0.5f);
}

void ATokyoHUD::DrawCredits()
{
	// Bat buoc theo giay phep ODbL: luon hien dong ghi cong du lieu ban do.
	Text(TEXT("Dữ liệu bản đồ © OpenStreetMap contributors (ODbL)"), SW - 16.f * U, SH - 28.f * U, 12.f,
		FLinearColor(1.f, 1.f, 1.f, 0.75f), false, 1.f);
}
