package wonderworks.client.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import wonderworks.client.Observer;

@Mixin(targets = "net.minecraft.server.MinecraftServer", remap = false)
abstract class Save {
    @Inject(method = "method_3723(ZZZ)Z", at = @At("RETURN"))
    private void afterSave(boolean quiet, boolean flush, boolean force, CallbackInfoReturnable<Boolean> result) {
        Observer.saved(this, flush, result.getReturnValueZ());
    }
}
