package wonderworks.client.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import wonderworks.client.Observer;

@Mixin(targets = "net.minecraft.class_442", remap = false)
abstract class Title {
    @Inject(method = "method_25394(Lnet/minecraft/class_332;IIF)V", at = @At("RETURN"))
    private void afterTitleRender(CallbackInfo info) { Observer.renderedTitle(); }
}
