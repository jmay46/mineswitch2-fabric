package wonderworks.client.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import wonderworks.client.Observer;

@Mixin(targets = "net.minecraft.class_757", remap = false)
abstract class World {
    @Inject(method = "method_3188(Lnet/minecraft/class_9779;)V", at = @At("RETURN"))
    private void afterWorldRender(CallbackInfo info) { Observer.renderedWorld(); }
}
