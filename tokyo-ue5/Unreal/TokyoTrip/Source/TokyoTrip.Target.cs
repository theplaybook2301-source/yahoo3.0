using UnrealBuildTool;
using System.Collections.Generic;

public class TokyoTripTarget : TargetRules
{
	public TokyoTripTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("TokyoTrip");
	}
}
