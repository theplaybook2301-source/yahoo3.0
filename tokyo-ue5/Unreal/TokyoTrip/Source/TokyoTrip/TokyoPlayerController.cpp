#include "TokyoPlayerController.h"
#include "TokyoTrip.h"
#include "TravelComponent.h"
#include "TokyoCharacter.h"
#include "TokyoCar.h"
#include "TokyoInterior.h"
#include "TokyoCity.h"
#include "TokyoDayNight.h"
#include "TokyoGraphics.h"
#include "Kismet/GameplayStatics.h"
#include "Components/AudioComponent.h"
#include "Sound/SoundWaveProcedural.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UnrealClient.h"
#include "Engine/World.h"

namespace
{
	const FLinearColor ColGood(0.55f, 1.f, 0.6f);
	const FLinearColor ColWarn(1.f, 0.55f, 0.45f);
	const FLinearColor ColInfo(0.6f, 0.85f, 1.f);
	const FLinearColor ColGold(1.f, 0.85f, 0.4f);
}

ATokyoPlayerController::ATokyoPlayerController()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = false;
	Travel = CreateDefaultSubobject<UTravelComponent>(TEXT("Travel"));
}

void ATokyoPlayerController::BeginPlay()
{
	Super::BeginPlay();
	if (!IsLocalController())
	{
		return;
	}
	SetInputMode(FInputModeGameOnly());
	SetShowMouseCursor(false);
	EnsureLoaded();
	// Chat luong do hoa: lan dau chay ban game thi do phan cung; luon ap dung do phan giai/Lumen theo muc.
	if (TokyoGraphics::InitOnStart(GetWorld()))
	{
		Toast(FString::Printf(TEXT("Đã tự chọn đồ họa theo máy: %s. Bấm G để đổi."),
			*TokyoGraphics::LevelName(TokyoGraphics::GetLevel())), ColInfo);
	}

	if (bLoaded)
	{
		Toast(FString::Printf(TEXT("Chào mừng trở lại Tokyo! Nhật ký: %d/%d, con dấu: %d/6."),
			Travel->NumDone(), TokyoData::Journal().Num(), Travel->NumStamps()), ColInfo);
	}
	else
	{
		ShowInfo(TEXT("Chào mừng tới Shibuya, Tokyo!"),
			TEXT("Bạn đang đứng cạnh tượng chú chó Hachikō, ngay bên giao lộ Scramble.\n\n")
			TEXT("Trong ví có ¥20,000 tiền mặt và một thẻ ngân hàng. Hãy đi dạo, vào bất kỳ tòa nhà nào, ")
			TEXT("ăn ramen, rút quẻ ở đền, hát karaoke, gửi bưu thiếp và tìm đủ 6 con dấu ")
			TEXT("(la bàn trên cùng màn hình chỉ hướng).\n\n")
			TEXT("WASD: đi   Chuột: nhìn   Shift: chạy   E: tương tác   Tab: túi đồ   J: nhật ký   H: trợ giúp\n\n")
			TEXT("Bấm E để bắt đầu."));
	}
}

void ATokyoPlayerController::EnsureLoaded()
{
	if (bTriedLoad)
	{
		return;
	}
	bTriedLoad = true;
	int32 Day = 1;
	float Hour = 9.5f;
	bLoaded = Travel->LoadTrip(Day, Hour, bHasSavedLocation, SavedLocation, SavedYaw);
	if (bLoaded)
	{
		if (ATokyoDayNight* DN = ATokyoDayNight::Get(this))
		{
			DN->SetDay(Day);
			// Mo man o preset gio (mac dinh Ban ngay); dat StartPreset = Custom de choi tiep gio da luu.
			if (!DN->StartsAtPreset())
			{
				DN->SetHour(Hour);
			}
		}
	}
}

void ATokyoPlayerController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	if (ATokyoCharacter* C = Cast<ATokyoCharacter>(InPawn))
	{
		Walker = C;
		EnsureLoaded();
		if (bLoaded && bHasSavedLocation && !bAppliedLocation)
		{
			C->SetActorLocation(SavedLocation, false, nullptr, ETeleportType::TeleportPhysics);
			SetControlRotation(FRotator(0.f, SavedYaw, 0.f));
		}
		bAppliedLocation = true;
	}
}

void ATokyoPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (IsLocalController() && Travel)
	{
		SaveNow();
	}
	StopAllSounds();
	Super::EndPlay(EndPlayReason);
}

void ATokyoPlayerController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	for (FTokyoToast& T : Toasts)
	{
		T.Age += DeltaSeconds;
	}
	Toasts.RemoveAll([](const FTokyoToast& T) { return T.Age > 7.f; });

	if (HideHUDFrames > 0)
	{
		if (--HideHUDFrames == 0)
		{
			FlashAlpha = 1.f;
		}
	}
	FlashAlpha = FMath::Max(0.f, FlashAlpha - DeltaSeconds * 3.f);
	FadeAlpha = FMath::Max(0.f, FadeAlpha - DeltaSeconds * 2.f);
	StampBannerTime = FMath::Max(0.f, StampBannerTime - DeltaSeconds);

	UpdateKaraoke(DeltaSeconds);

	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 i = Sounds.Num() - 1; i >= 0; --i)
	{
		UAudioComponent* AC = Sounds[i].Component.Get();
		if (!AC || Now > Sounds[i].EndTime)
		{
			if (AC)
			{
				AC->Stop();
			}
			Sounds.RemoveAtSwap(i);
		}
	}

	ATokyoDayNight* DN = ATokyoDayNight::Get(this);

	if (IsDriving() && Car)
	{
		const FVector L = Car->GetActorLocation();
		DriveDistance += static_cast<float>(FVector::Dist2D(L, LastCarLocation));
		LastCarLocation = L;
		if (DriveDistance > 30000.f)
		{
			Travel->MarkDone(TEXT("drive"));
		}
	}
	else if (!IsIndoors() && Walker && GetPawn() == Walker)
	{
		if (DN && DN->GetNight() > 0.85f)
		{
			Travel->MarkDone(TEXT("night"));
		}
		TipTimer += DeltaSeconds;
		if (TipTimer > 150.f && !IsModal())
		{
			TipTimer = 0.f;
			Toast(FString(TEXT("Mẹo: ")) + TokyoData::StreetTip(TipIndex++), ColInfo);
		}
	}

	AutoSaveTimer += DeltaSeconds;
	if (AutoSaveTimer > 60.f)
	{
		AutoSaveTimer = 0.f;
		SaveNow();
	}
}

// ------------------------------------------------------------------ giao dien

void ATokyoPlayerController::Toast(const FString& Text, FLinearColor Color)
{
	FTokyoToast T;
	T.Text = Text;
	T.Color = Color;
	Toasts.Add(T);
	if (Toasts.Num() > 6)
	{
		Toasts.RemoveAt(0);
	}
	UE_LOG(LogTokyo, Log, TEXT("%s"), *Text);
}

void ATokyoPlayerController::OpenMenu(const FString& Title, const TArray<FString>& Options,
	TFunction<void(int32)> OnPick, const FString& Footer, bool bKeepOpen)
{
	Menu.bOpen = true;
	Menu.bKeepOpen = bKeepOpen;
	Menu.Title = Title;
	Menu.Options = Options;
	Menu.Footer = Footer;
	Menu.Selected = 0;
	Menu.OnPick = MoveTemp(OnPick);
	Panel = ETokyoPanel::None;
	PlayTune(TEXT("A5:0.5"), 400.f, 0.08f);
}

void ATokyoPlayerController::CloseMenu()
{
	Menu.bOpen = false;
	Menu.OnPick = nullptr;
}

void ATokyoPlayerController::ShowInfo(const FString& Title, const FString& Body)
{
	InfoTitle = Title;
	InfoBody = Body;
	Panel = ETokyoPanel::Info;
}

void ATokyoPlayerController::TogglePanel(ETokyoPanel NewPanel)
{
	if (Menu.bOpen || Karaoke.bActive)
	{
		return;
	}
	Panel = (Panel == NewPanel) ? ETokyoPanel::None : NewPanel;
}

bool ATokyoPlayerController::IsModal() const
{
	return Menu.bOpen || Karaoke.bActive || Panel == ETokyoPanel::Info;
}

void ATokyoPlayerController::MenuMove(int32 Delta)
{
	if (!Menu.bOpen || Menu.Options.Num() == 0)
	{
		return;
	}
	Menu.Selected = (Menu.Selected + Delta + Menu.Options.Num()) % Menu.Options.Num();
	PlayTune(TEXT("E6:0.25"), 600.f, 0.05f);
}

void ATokyoPlayerController::MenuConfirm()
{
	if (Panel == ETokyoPanel::Info && !Menu.bOpen)
	{
		Panel = ETokyoPanel::None;
		return;
	}
	if (!Menu.bOpen)
	{
		return;
	}
	const int32 Pick = Menu.Selected;
	TFunction<void(int32)> Fn = Menu.OnPick;
	if (!Menu.bKeepOpen)
	{
		CloseMenu();
	}
	if (Fn)
	{
		Fn(Pick);
	}
}

void ATokyoPlayerController::MenuCancel()
{
	if (Karaoke.bActive)
	{
		StopKaraoke();
		Toast(TEXT("Đã dừng bài hát."));
		return;
	}
	if (Menu.bOpen)
	{
		CloseMenu();
		return;
	}
	Panel = ETokyoPanel::None;
}

// ------------------------------------------------------------------ the gioi

void ATokyoPlayerController::SetFocus(AActor* Actor, const FTokyoUse& Use)
{
	FocusActor = Actor;
	FocusUse = Actor ? Use : FTokyoUse();
}

void ATokyoPlayerController::UseFocus()
{
	AActor* Target = FocusActor.Get();
	if (!Target || !FocusUse.IsValid())
	{
		return;
	}
	if (ITokyoUsable* Usable = Cast<ITokyoUsable>(Target))
	{
		const FTokyoUse Use = FocusUse;
		Usable->DoUse(this, Use);
	}
}

FVector ATokyoPlayerController::GetPlayerLocation() const
{
	const APawn* P = GetPawn();
	return P ? P->GetActorLocation() : FVector::ZeroVector;
}

void ATokyoPlayerController::EnterBuilding(const FTokyoDoor& Door)
{
	if (!Walker || IsDriving())
	{
		return;
	}
	Walker->DropHeld();
	CurrentDoor = Door;
	SpawnInterior(1);
	if (ATokyoDayNight* DN = ATokyoDayNight::Get(this))
	{
		DN->SetIndoor(true);
	}
	PlayTune(TEXT("E5:1 C5:2"), 200.f, 0.12f);

	const uint8 Key = static_cast<uint8>(Door.Place);
	if (!TipsShown.Contains(Key))
	{
		TipsShown.Add(Key);
		Toast(FString(TEXT("Mẹo: ")) + TokyoData::PlaceTip(Door.Place), ColInfo);
	}
}

void ATokyoPlayerController::SpawnInterior(int32 Floor)
{
	if (Interior)
	{
		Interior->Destroy();
		Interior = nullptr;
	}
	UWorld* World = GetWorld();
	const FVector Base(CurrentDoor.Location.X, CurrentDoor.Location.Y, -ATokyoInterior::Depth);
	const FRotator Rot(0.f, CurrentDoor.Yaw + 180.f, 0.f);
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Interior = World->SpawnActor<ATokyoInterior>(ATokyoInterior::StaticClass(), Base, Rot, Params);
	if (!Interior)
	{
		Toast(TEXT("Không mở được cửa."), ColWarn);
		return;
	}
	Interior->Build(CurrentDoor, Floor);
	CurrentFloor = Floor;
	const FTransform Entry = Interior->GetEntryTransform();
	Walker->SetActorLocation(Entry.GetLocation(), false, nullptr, ETeleportType::TeleportPhysics);
	Walker->GetCharacterMovement()->StopMovementImmediately();
	SetControlRotation(Entry.Rotator());
	FadeAlpha = 1.f;
}

void ATokyoPlayerController::ExitBuilding()
{
	if (!Interior || !Walker)
	{
		return;
	}
	Walker->DropHeld();
	Interior->Destroy();
	Interior = nullptr;
	const FVector Out = CurrentDoor.Location + CurrentDoor.Outward() * 150.f + FVector(0.f, 0.f, 110.f);
	Walker->SetActorLocation(Out, false, nullptr, ETeleportType::TeleportPhysics);
	Walker->GetCharacterMovement()->StopMovementImmediately();
	SetControlRotation(FRotator(0.f, CurrentDoor.Yaw, 0.f));
	if (ATokyoDayNight* DN = ATokyoDayNight::Get(this))
	{
		DN->SetIndoor(false);
	}
	FadeAlpha = 1.f;
	PlayTune(TEXT("C5:1 E5:2"), 200.f, 0.1f);
}

void ATokyoPlayerController::OpenElevator()
{
	const int32 Floors = FMath::Clamp(CurrentDoor.Floors, 1, 60);
	if (Floors <= 1)
	{
		Toast(TEXT("Tòa nhà này chỉ có một tầng."));
		return;
	}
	TArray<FString> Opts;
	for (int32 F = 1; F <= Floors; ++F)
	{
		FString Label = FString::Printf(TEXT("Tầng %d"), F);
		if (F == 1)
		{
			Label += TEXT(" (") + TokyoData::PlaceName(CurrentDoor.Place, CurrentDoor.Sub) + TEXT(")");
		}
		else
		{
			Label += CurrentDoor.Floors >= 5 ? TEXT(" (văn phòng)") : TEXT(" (căn hộ)");
		}
		if (F == CurrentFloor)
		{
			Label += TEXT("  < đang ở đây");
		}
		Opts.Add(Label);
	}
	OpenMenu(TEXT("Thang máy"), Opts, [this](int32 Pick)
	{
		const int32 Floor = Pick + 1;
		if (Floor != CurrentFloor && Walker)
		{
			Walker->DropHeld();
			PlayTune(TEXT("C6:0.5 R:0.5 G5:1"), 240.f, 0.1f);
			SpawnInterior(Floor);
		}
	}, TEXT("Lên xuống bằng chuột lăn hoặc phím mũi tên"));
	Menu.Selected = FMath::Clamp(CurrentFloor - 1, 0, Opts.Num() - 1);
}

bool ATokyoPlayerController::IsDriving() const
{
	return Car != nullptr && GetPawn() == Car;
}

void ATokyoPlayerController::EnterCar(ATokyoCar* InCar)
{
	if (!Walker || !InCar || IsIndoors() || IsDriving())
	{
		return;
	}
	Walker->DropHeld();
	Walker->SetFlashlight(false);
	Car = InCar;
	Walker->GetCharacterMovement()->DisableMovement();
	Walker->SetActorHiddenInGame(true);
	Walker->SetActorEnableCollision(false);
	Possess(Car);
	LastCarLocation = Car->GetActorLocation();
	SetFocus(nullptr, FTokyoUse());
	Toast(TEXT("W/S: ga, phanh   A/D: lái   Space: phanh tay   C: đổi camera   E: xuống xe"), ColInfo);
	Toast(TEXT("Ở Nhật xe chạy bên TRÁI đường, vô lăng nằm bên phải."), ColGold);
}

void ATokyoPlayerController::ExitCar()
{
	if (!Car || !Walker)
	{
		return;
	}
	ATokyoCar* Old = Car;
	const FVector Base = Old->GetActorLocation();
	const FVector Right = Old->GetActorRightVector();
	const FVector Fwd = Old->GetActorForwardVector();
	const FVector Candidates[] =
	{
		Base - Right * 230.f, Base + Right * 230.f, Base - Fwd * 380.f, Base + Fwd * 380.f
	};
	const FRotator Rot(0.f, Old->GetActorRotation().Yaw, 0.f);

	Walker->SetActorEnableCollision(true);
	FVector Spot = Candidates[0] + FVector(0.f, 0.f, 120.f);
	for (const FVector& C : Candidates)
	{
		FVector Test = C + FVector(0.f, 0.f, 120.f);
		if (GetWorld()->FindTeleportSpot(Walker, Test, Rot))
		{
			Spot = Test;
			break;
		}
	}
	Walker->SetActorLocation(Spot, false, nullptr, ETeleportType::TeleportPhysics);
	Walker->SetActorHiddenInGame(false);
	Walker->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	Possess(Walker);
	SetControlRotation(Rot);
	Car = nullptr;
}

// ------------------------------------------------------------------ mua ban

void ATokyoPlayerController::OpenShop(int32 MenuId)
{
	const TArray<const FTokyoItem*> List = TokyoData::MenuItems(MenuId);
	TArray<FString> Opts;
	for (const FTokyoItem* I : List)
	{
		Opts.Add(FString::Printf(TEXT("%s     %s"), *I->Name, *TokyoData::Yen(I->Price)));
	}
	Opts.Add(TEXT("Thôi, cảm ơn"));
	FString Footer = FString::Printf(TEXT("Tiền mặt %s"), *TokyoData::Yen(Travel->Yen));
	if (Travel->bHasIC)
	{
		Footer += FString::Printf(TEXT("   ·   Thẻ IC %s"), *TokyoData::Yen(Travel->ICYen));
	}
	OpenMenu(TokyoData::MenuTitle(MenuId), Opts, [this, MenuId](int32 Pick) { BuySelected(MenuId, Pick); },
		Footer, true);
}

void ATokyoPlayerController::BuySelected(int32 MenuId, int32 Index)
{
	const TArray<const FTokyoItem*> List = TokyoData::MenuItems(MenuId);
	if (!List.IsValidIndex(Index))
	{
		CloseMenu();
		return;
	}
	const FTokyoItem* I = List[Index];
	const bool bAllowIC = MenuId == TokyoMenu::KonbiniFood || MenuId == TokyoMenu::KonbiniDrink ||
		MenuId == TokyoMenu::KonbiniGoods || MenuId == TokyoMenu::Vending;
	if (!Travel->Pay(I->Price, bAllowIC))
	{
		PlayTune(TEXT("C4:1 R:0.5 C4:1"), 300.f, 0.12f);
		return;
	}
	if (Travel->LastPayment() == TEXT("thẻ IC"))
	{
		PlayTune(TEXT("A5:0.5 R:0.2 A5:0.5"), 400.f, 0.12f);
	}
	else
	{
		PlayTune(TEXT("B5:0.5 E6:1"), 480.f, 0.12f);
	}
	if (MenuId == TokyoMenu::Vending)
	{
		PlayTune(TEXT("R:1 C3:0.5 X:0.5"), 240.f, 0.25f);
	}

	if (I->bEatHere)
	{
		Toast(FString::Printf(TEXT("%s (%s): %s"), *I->Name, *TokyoData::Yen(I->Price), *I->UseText), ColGold);
		Travel->MarkDone(I->JournalOnBuy);
		Travel->MarkDone(I->JournalOnUse);
	}
	else
	{
		Travel->AddItem(I->Id);
		Toast(FString::Printf(TEXT("Đã mua %s (%s, trả bằng %s). Bấm Tab để xem túi."), *I->Name,
			*TokyoData::Yen(I->Price), *Travel->LastPayment()), ColGood);
		Travel->MarkDone(I->JournalOnBuy);
	}

	Menu.Footer = FString::Printf(TEXT("Tiền mặt %s"), *TokyoData::Yen(Travel->Yen));
	if (Travel->bHasIC)
	{
		Menu.Footer += FString::Printf(TEXT("   ·   Thẻ IC %s"), *TokyoData::Yen(Travel->ICYen));
	}
}

void ATokyoPlayerController::OpenBag()
{
	if (Menu.bOpen || Karaoke.bActive)
	{
		return;
	}
	BagIds.Reset();
	TArray<FString> Opts;
	for (const FTokyoItem& I : TokyoData::Items())
	{
		const int32 N = Travel->CountOf(I.Id);
		if (N > 0)
		{
			BagIds.Add(I.Id);
			Opts.Add(FString::Printf(TEXT("%s   x%d"), *I.Name, N));
		}
	}
	if (Opts.Num() == 0)
	{
		Toast(TEXT("Túi đồ đang trống. Ghé konbini hoặc cửa hàng lưu niệm nhé."));
		return;
	}
	Opts.Add(TEXT("Đóng túi"));
	FString Footer = FString::Printf(TEXT("Tiền mặt %s   ·   Thẻ ngân hàng %s"), *TokyoData::Yen(Travel->Yen),
		*TokyoData::Yen(Travel->CardYen));
	if (Travel->bHasIC)
	{
		Footer += FString::Printf(TEXT("   ·   Thẻ IC %s"), *TokyoData::Yen(Travel->ICYen));
	}
	OpenMenu(TEXT("Túi đồ (chọn để dùng)"), Opts, [this](int32 Pick)
	{
		if (BagIds.IsValidIndex(Pick))
		{
			UseBagItem(BagIds[Pick]);
		}
	}, Footer);
}

void ATokyoPlayerController::UseBagItem(FName Id)
{
	const FTokyoItem* I = TokyoData::FindItem(Id);
	if (!I)
	{
		return;
	}
	if (Id == TEXT("postcard"))
	{
		Toast(TEXT("Bưu thiếp: tìm hòm thư màu đỏ trên phố và bấm E để gửi."), ColInfo);
		return;
	}
	if (I->bConsumable)
	{
		if (Walker && GetPawn() == Walker && Walker->GetVelocity().Size2D() > 50.f)
		{
			Toast(TEXT("Người Nhật ít vừa đi vừa ăn. Dừng lại rồi hãy ăn nhé."), ColInfo);
			return;
		}
		Travel->TakeItem(Id);
		Travel->MarkDone(I->JournalOnUse);
		PlayTune(TEXT("G4:0.5 C5:0.5"), 300.f, 0.1f);
	}
	ShowInfo(I->Name, I->UseText);
}

// ------------------------------------------------------------------ hoat dong

void ATokyoPlayerController::PostCard()
{
	if (Travel->CountOf(TEXT("postcard")) <= 0)
	{
		Toast(TEXT("Bạn chưa có bưu thiếp. Mua ở konbini hoặc cửa hàng lưu niệm."), ColWarn);
		return;
	}
	TArray<FString> Opts;
	Opts.Add(TEXT("Gửi về nhà ở Việt Nam"));
	Opts.Add(TEXT("Gửi cho bạn thân"));
	Opts.Add(TEXT("Gửi cho chính mình làm kỷ niệm"));
	Opts.Add(TEXT("Thôi"));
	OpenMenu(TEXT("Hòm thư đỏ: gửi bưu thiếp"), Opts, [this](int32 Pick)
	{
		if (Pick > 2 || !Travel->TakeItem(TEXT("postcard")))
		{
			return;
		}
		Travel->PostcardsSent++;
		PlayTune(TEXT("G4:0.5 C5:0.5 E5:1"), 260.f, 0.12f);
		static const TCHAR* Who[] = { TEXT("gia đình"), TEXT("bạn thân"), TEXT("chính bạn") };
		Toast(FString::Printf(TEXT("Bưu thiếp đã nằm trong hòm thư, khoảng 1 tuần nữa sẽ tới tay %s."), Who[Pick]), ColGood);
		Travel->MarkDone(TEXT("postcard"));
	}, TEXT("Khe bên phải dành cho thư quốc tế"));
}

void ATokyoPlayerController::DrawOmikuji()
{
	if (!Travel->Pay(100))
	{
		return;
	}
	PlayTune(TEXT("X:0.25 X:0.25 X:0.25 X:0.25 R:0.5 C6:1"), 300.f, 0.15f);
	const TArray<FTokyoFortune>& All = TokyoData::Fortunes();
	int32 Total = 0;
	for (const FTokyoFortune& F : All)
	{
		Total += F.Weight;
	}
	int32 Roll = FMath::RandRange(0, FMath::Max(0, Total - 1));
	const FTokyoFortune* Pick = &All[0];
	for (const FTokyoFortune& F : All)
	{
		if (Roll < F.Weight)
		{
			Pick = &F;
			break;
		}
		Roll -= F.Weight;
	}
	Travel->Fortunes++;
	const FString Tail = Pick->bBad
		? TEXT("\n\nBạn buộc mảnh giấy lên giá omikuji để gửi vận xui lại ở đền.")
		: TEXT("\n\nBạn gấp quẻ lại, cất vào ví để giữ may mắn.");
	ShowInfo(FString(TEXT("Omikuji: ")) + Pick->Rank, Pick->Text + Tail);
	Travel->MarkDone(TEXT("omikuji"));
}

void ATokyoPlayerController::Pray()
{
	if (!Travel->Pay(5))
	{
		return;
	}
	PlayTune(TEXT("X:0.25 R:0.75 G3:3 R:1 X:0.5 R:0.5 X:0.5"), 120.f, 0.25f);
	FString Body = TEXT("Bạn thả đồng 5 yên vào hòm công đức. Người Nhật thích dùng đồng 5 yên (go-en) ")
		TEXT("vì đọc giống chữ \"duyên lành\".\n\n")
		TEXT("Rung chuông · cúi chào hai lần · vỗ tay hai lần · chắp tay cầu nguyện · cúi chào một lần.");
	if (!bPurified)
	{
		Body += TEXT("\n\nLần sau nhớ rửa tay ở bể nước temizuya trước khi cầu nguyện nhé.");
	}
	ShowInfo(TEXT("Cầu nguyện ở đền"), Body);
	Travel->MarkDone(TEXT("pray"));
}

void ATokyoPlayerController::Purify()
{
	bPurified = true;
	PlayTune(TEXT("X:0.25 R:0.25 X:0.25 R:0.25 X:0.25"), 200.f, 0.08f);
	Toast(TEXT("Temizuya: cầm gáo tay phải rửa tay trái, đổi tay rửa tay phải, hứng nước súc miệng, rồi dựng gáo cho nước chảy rửa cán."), ColInfo);
}

void ATokyoPlayerController::UseATM()
{
	TArray<FString> Opts;
	Opts.Add(TEXT("Rút ¥10,000"));
	Opts.Add(TEXT("Rút ¥30,000"));
	Opts.Add(TEXT("Xem số dư"));
	Opts.Add(TEXT("Thôi"));
	OpenMenu(TEXT("ATM (có tiếng Anh, nhận thẻ nước ngoài)"), Opts, [this](int32 Pick)
	{
		const int32 Fee = 110;
		if (Pick == 2)
		{
			Toast(FString::Printf(TEXT("Số dư thẻ ngân hàng: %s"), *TokyoData::Yen(Travel->CardYen)), ColInfo);
			return;
		}
		const int32 Amount = Pick == 0 ? 10000 : (Pick == 1 ? 30000 : 0);
		if (Amount == 0)
		{
			return;
		}
		if (Travel->CardYen < Amount + Fee)
		{
			Toast(TEXT("Số dư thẻ không đủ."), ColWarn);
			return;
		}
		Travel->CardYen -= Amount + Fee;
		Travel->Yen += Amount;
		PlayTune(TEXT("X:0.25 X:0.25 X:0.25 R:0.5 C5:0.5 G5:1"), 300.f, 0.15f);
		Toast(FString::Printf(TEXT("Đã rút %s (phí %s). Tiền mặt: %s"), *TokyoData::Yen(Amount),
			*TokyoData::Yen(Fee), *TokyoData::Yen(Travel->Yen)), ColGood);
	});
}

void ATokyoPlayerController::UseTicketMachine()
{
	TArray<FString> Opts;
	if (!Travel->bHasIC)
	{
		Opts.Add(TEXT("Mua thẻ IC mới (¥2,000, gồm ¥500 tiền cọc)"));
		Opts.Add(TEXT("Thôi"));
		OpenMenu(TEXT("Máy bán vé"), Opts, [this](int32 Pick)
		{
			if (Pick != 0 || !Travel->Pay(2000))
			{
				return;
			}
			Travel->bHasIC = true;
			Travel->ICYen = 1500;
			PlayTune(TEXT("C5:0.5 E5:0.5 G5:0.5 C6:1"), 300.f, 0.12f);
			Toast(TEXT("Đã có thẻ IC với ¥1,500. Chạm thẻ để đi tàu, mua ở konbini và máy bán nước."), ColGood);
			Travel->MarkDone(TEXT("iccard"));
		});
		return;
	}
	Opts.Add(TEXT("Nạp ¥1,000 vào thẻ IC"));
	Opts.Add(TEXT("Nạp ¥3,000 vào thẻ IC"));
	Opts.Add(TEXT("Xem số dư thẻ IC"));
	Opts.Add(TEXT("Thôi"));
	OpenMenu(TEXT("Máy bán vé: nạp thẻ IC"), Opts, [this](int32 Pick)
	{
		if (Pick == 2)
		{
			Toast(FString::Printf(TEXT("Thẻ IC còn %s"), *TokyoData::Yen(Travel->ICYen)), ColInfo);
			return;
		}
		const int32 Amount = Pick == 0 ? 1000 : (Pick == 1 ? 3000 : 0);
		if (Amount == 0 || !Travel->Pay(Amount))
		{
			return;
		}
		Travel->ICYen += Amount;
		PlayTune(TEXT("C5:0.5 G5:1"), 300.f, 0.12f);
		Toast(FString::Printf(TEXT("Đã nạp %s. Thẻ IC còn %s"), *TokyoData::Yen(Amount), *TokyoData::Yen(Travel->ICYen)), ColGood);
	});
}

void ATokyoPlayerController::TapGate()
{
	if (!Travel->bHasIC)
	{
		PlayTune(TEXT("C4:1 R:0.25 C4:1"), 300.f, 0.15f);
		Toast(TEXT("Cổng đóng: cần thẻ IC. Mua ở máy bán vé ngay bên cạnh."), ColWarn);
		return;
	}
	PlayTune(TEXT("A5:0.4 R:0.15 A5:0.4"), 300.f, 0.15f);
	Toast(TEXT("Píp! Cổng mở. Tàu điện sẽ có ở giai đoạn 6, hiện nhà ga chỉ để tham quan."), ColInfo);
}

// ------------------------------------------------------------------ karaoke

void ATokyoPlayerController::StartKaraoke()
{
	const TArray<FTokyoSong>& Songs = TokyoData::Songs();
	TArray<FString> Opts;
	for (const FTokyoSong& S : Songs)
	{
		Opts.Add(S.Title);
	}
	Opts.Add(TEXT("Thôi"));
	OpenMenu(TEXT("Karaoke: chọn bài (¥600 / 30 phút)"), Opts, [this](int32 Pick)
	{
		const TArray<FTokyoSong>& All = TokyoData::Songs();
		if (!All.IsValidIndex(Pick) || !Travel->Pay(600))
		{
			return;
		}
		const FTokyoSong& Song = All[Pick];
		Karaoke = FTokyoKaraoke();
		Karaoke.bActive = true;
		Karaoke.Song = Pick;

		const float CountIn = 4.f * 60.f / Song.Bpm;
		TArray<FTokyoNote> Notes;
		// Dem nhip: 4 tieng go truoc khi vao bai.
		for (int32 i = 0; i < 4; ++i)
		{
			FTokyoNote Tick;
			Tick.Freq = -1.f;
			Tick.Seconds = 60.f / Song.Bpm;
			Notes.Add(Tick);
		}
		float T = CountIn;
		for (const FTokyoSongLine& Line : Song.Lines)
		{
			Karaoke.LineStarts.Add(T);
			for (const FTokyoNote& N : TokyoData::ParseTune(Line.Tune, Song.Bpm))
			{
				if (N.Freq > 0.f)
				{
					Karaoke.NoteTimes.Add(T);
					Karaoke.NoteState.Add(0);
				}
				Notes.Add(N);
				T += N.Seconds;
			}
		}
		Karaoke.Length = T;
		PlayNotes(Notes, 0.22f);
		if (Sounds.Num() > 0)
		{
			KaraokeSound = Sounds.Last().Component;
		}
	}, TEXT("Bấm Space đúng lúc nốt nhạc chạm vạch để ghi điểm"));
}

void ATokyoPlayerController::KaraokeBeat()
{
	if (!Karaoke.bActive)
	{
		return;
	}
	int32 Best = INDEX_NONE;
	float BestDist = 0.22f;
	for (int32 i = 0; i < Karaoke.NoteTimes.Num(); ++i)
	{
		const float D = FMath::Abs(Karaoke.NoteTimes[i] - Karaoke.Time);
		if (Karaoke.NoteState[i] == 0 && D < BestDist)
		{
			BestDist = D;
			Best = i;
		}
	}
	if (Best != INDEX_NONE)
	{
		Karaoke.NoteState[Best] = 1;
		Karaoke.Hits++;
		Karaoke.Feedback = 1.f;
	}
	else
	{
		Karaoke.Feedback = -1.f;
	}
}

void ATokyoPlayerController::UpdateKaraoke(float DeltaSeconds)
{
	if (!Karaoke.bActive)
	{
		return;
	}
	Karaoke.Time += DeltaSeconds;
	Karaoke.Feedback = FMath::FInterpTo(Karaoke.Feedback, 0.f, DeltaSeconds, 4.f);
	for (int32 i = 0; i < Karaoke.NoteTimes.Num(); ++i)
	{
		if (Karaoke.NoteState[i] == 0 && Karaoke.Time > Karaoke.NoteTimes[i] + 0.25f)
		{
			Karaoke.NoteState[i] = 2;
		}
	}
	if (Karaoke.Time > Karaoke.Length + 0.8f)
	{
		FinishKaraoke();
	}
}

void ATokyoPlayerController::FinishKaraoke()
{
	const int32 Total = FMath::Max(1, Karaoke.NoteTimes.Num());
	const int32 Score = FMath::RoundToInt(100.f * Karaoke.Hits / Total);
	const FString Title = TokyoData::Songs().IsValidIndex(Karaoke.Song) ? TokyoData::Songs()[Karaoke.Song].Title : FString();
	Karaoke.bActive = false;
	FString Comment;
	if (Score >= 90) Comment = TEXT("Tuyệt đỉnh! Cả phòng đứng dậy vỗ tay.");
	else if (Score >= 70) Comment = TEXT("Hát hay lắm! Thêm một bài nữa không?");
	else if (Score >= 40) Comment = TEXT("Ổn đấy. Karaoke quan trọng nhất là vui!");
	else Comment = TEXT("Lệch nhịp một chút, nhưng ai cũng cười vui. Thử lại nhé!");
	PlayTune(TEXT("C5:0.5 E5:0.5 G5:0.5 C6:1.5"), 260.f, 0.15f);
	ShowInfo(FString::Printf(TEXT("%s: %d điểm"), *Title, Score), Comment);
	Travel->MarkDone(TEXT("karaoke"));
}

void ATokyoPlayerController::StopKaraoke()
{
	Karaoke.bActive = false;
	if (UAudioComponent* AC = KaraokeSound.Get())
	{
		AC->Stop();
	}
}

// ------------------------------------------------------------------ khac

void ATokyoPlayerController::Rest()
{
	ATokyoDayNight* DN = ATokyoDayNight::Get(this);
	if (!DN)
	{
		return;
	}
	if (DN->GetHour() >= 7.f)
	{
		DN->SetDay(DN->GetDay() + 1);
	}
	DN->SetHour(7.f);
	FadeAlpha = 1.f;
	PlayTune(TEXT("G4:1 E4:1 C4:2"), 120.f, 0.1f);
	ShowInfo(TEXT("Một giấc ngon lành"), FString::Printf(
		TEXT("Bạn ngả lưng trên chiếu tatami thơm mùi cỏ. Sáng ngày %d, 7 giờ: Tokyo đã thức dậy, ")
		TEXT("tàu điện bắt đầu đông. Chuyến đi đã được lưu."), DN->GetDay()));
	Travel->MarkDone(TEXT("rest"));
	SaveNow();
}

void ATokyoPlayerController::TakePhoto()
{
	FScreenshotRequest::RequestScreenshot(false);
	HideHUDFrames = 3;
	Travel->Photos++;
	PlayTune(TEXT("X:0.15 R:0.1 X:0.15"), 400.f, 0.25f);
	Toast(FString::Printf(TEXT("Đã chụp ảnh #%d (thư mục Saved/Screenshots)."), Travel->Photos));

	if (!IsIndoors() && !IsDriving())
	{
		if (ATokyoCity* City = ATokyoCity::Get(this))
		{
			FVector Statue;
			if (City->GetStampLocation(1, Statue) && FVector::Dist2D(Statue, GetPlayerLocation()) < 2500.f)
			{
				Travel->MarkDone(TEXT("hachiko"));
			}
		}
	}
}

void ATokyoPlayerController::CollectStamp(int32 Index)
{
	const TArray<FString>& Names = TokyoData::StampNames();
	const FString Name = Names.IsValidIndex(Index) ? Names[Index] : FString();
	if (!Travel->AddStamp(Index))
	{
		Toast(FString::Printf(TEXT("Sổ đã có con dấu \"%s\" rồi."), *Name));
		return;
	}
	StampBanner = Name;
	StampBannerTime = 3.5f;
	PlayTune(TEXT("X:0.5 R:0.5 C5:0.5 E5:0.5 G5:0.5 C6:1.5"), 260.f, 0.18f);
	Toast(FString::Printf(TEXT("Đóng dấu: %s  (%d/6)"), *Name, Travel->NumStamps()), ColGold);
	if (Travel->NumStamps() == UTravelComponent::NumStampSpots)
	{
		ShowInfo(TEXT("Sổ đóng dấu đã đầy!"),
			TEXT("Bạn đã đi khắp Shibuya và có đủ 6 con dấu. Ở Nhật, sưu tầm con dấu (eki stamp) ")
			TEXT("là thú vui của cả người lớn lẫn trẻ em. Chúc mừng nhà du lịch!"));
	}
	SaveNow();
}

void ATokyoPlayerController::SkipHour()
{
	if (ATokyoDayNight* DN = ATokyoDayNight::Get(this))
	{
		DN->AddHours(1.f);
		Toast(FString::Printf(TEXT("Thời gian: %s"), *DN->GetClockText()), ColInfo);
	}
}

void ATokyoPlayerController::SaveNow()
{
	if (!Travel)
	{
		return;
	}
	ATokyoDayNight* DN = ATokyoDayNight::Get(this);
	const bool bOutdoorWalk = Walker && GetPawn() == Walker && !IsIndoors();
	const FVector Loc = bOutdoorWalk ? Walker->GetActorLocation() : (IsIndoors() ? CurrentDoor.Location +
		CurrentDoor.Outward() * 150.f + FVector(0.f, 0.f, 110.f) : GetPlayerLocation() + FVector(0.f, 0.f, 150.f));
	const float Yaw = GetControlRotation().Yaw;
	Travel->SaveTrip(DN ? DN->GetDay() : 1, DN ? DN->GetHour() : 9.5f, Walker != nullptr, Loc, Yaw);
}

// ------------------------------------------------------------------ am thanh

void ATokyoPlayerController::PlayTune(const FString& Tune, float Bpm, float Volume)
{
	PlayNotes(TokyoData::ParseTune(Tune, Bpm), Volume);
}

void ATokyoPlayerController::PlayNotes(const TArray<FTokyoNote>& Notes, float Volume)
{
	UWorld* World = GetWorld();
	if (!World || !IsLocalController() || Notes.Num() == 0)
	{
		return;
	}
	const int32 Rate = 22050;
	float Total = 0.f;
	for (const FTokyoNote& N : Notes)
	{
		Total += N.Seconds;
	}
	const float Tail = 0.3f;
	TArray<int16> Pcm;
	Pcm.Reserve(FMath::CeilToInt((Total + Tail) * Rate));
	FRandomStream Noise(1234);
	for (const FTokyoNote& N : Notes)
	{
		const int32 Count = FMath::Max(1, FMath::RoundToInt(N.Seconds * Rate));
		for (int32 i = 0; i < Count; ++i)
		{
			const float T = static_cast<float>(i) / Rate;
			float S = 0.f;
			if (N.Freq > 0.f)
			{
				const float Env = FMath::Min(1.f, T / 0.008f) * FMath::Exp(-T * 3.f);
				const float Ph = 2.f * UE_PI * N.Freq * T;
				S = Env * (FMath::Sin(Ph) + 0.3f * FMath::Sin(2.f * Ph) + 0.1f * FMath::Sin(3.f * Ph)) * 0.7f;
			}
			else if (N.Freq < 0.f)
			{
				S = FMath::Exp(-T * 45.f) * Noise.FRandRange(-1.f, 1.f);
			}
			Pcm.Add(static_cast<int16>(FMath::Clamp(S * Volume * 32767.f, -32767.f, 32767.f)));
		}
	}
	Pcm.AddZeroed(FMath::RoundToInt(Tail * Rate));

	USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(this);
	Wave->SetSampleRate(Rate);
	Wave->NumChannels = 1;
	Wave->SoundGroup = SOUNDGROUP_Default;
	Wave->bLooping = false;
	Wave->QueueAudio(reinterpret_cast<const uint8*>(Pcm.GetData()), Pcm.Num() * sizeof(int16));
	if (UAudioComponent* AC = UGameplayStatics::SpawnSound2D(this, Wave))
	{
		FTokyoSound S;
		S.Component = AC;
		S.EndTime = World->GetTimeSeconds() + Total + Tail;
		Sounds.Add(S);
	}
}

void ATokyoPlayerController::StopAllSounds()
{
	for (FTokyoSound& S : Sounds)
	{
		if (UAudioComponent* AC = S.Component.Get())
		{
			AC->Stop();
		}
	}
	Sounds.Reset();
}
