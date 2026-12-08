using UnrealBuildTool;
using System.Collections.Generic;

public class TokyoTripEditorTarget : TargetRules
{
	public TokyoTripEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("TokyoTrip");
	}
}
