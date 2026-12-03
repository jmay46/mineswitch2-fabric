package wonderworks.client.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import wonderworks.client.Observer;

@Mixin(targets = "com.mojang.blaze3d.systems.RenderSystem", remap = false)
abstract class Present {
    @Inject(method = "flipFrame(J)V", at = @At("RETURN"))
    private static void afterSwap(CallbackInfo info) { Observer.swapped(); }
}
