using UnrealBuildTool;

public class TokyoTrip : ModuleRules
{
	public TokyoTrip(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput",
			"ChaosVehicles", "PhysicsCore", "Json", "JsonUtilities", "Slate", "SlateCore"
		});
	}
}
