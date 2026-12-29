import java.io.*;
import java.net.URL;
import java.util.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import org.objectweb.asm.tree.analysis.*;
import org.spongepowered.asm.launch.*;
import org.spongepowered.asm.launch.platform.container.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.transformer.*;
import org.spongepowered.asm.service.*;
import org.spongepowered.asm.logging.*;
import com.google.gson.*;

/**
 * Offline test service for the PlayerEngine mixins. Uses actual Minecraft classes as
 * transformer inputs without initializing them. Each side runs in a fresh JVM.
 * No other mods are applied, so live Fabric compatibility still needs in-game testing.
 */
@SuppressWarnings({"unchecked","deprecation"})
public class Offline extends MixinServiceAbstract implements IGlobalPropertyService, IClassProvider, IClassBytecodeProvider {
    record Key(String k) implements IPropertyKey {}
    static Map<IPropertyKey,Object> props = new HashMap<>();
    public IPropertyKey resolveKey(String k){return new Key(k);}
    public <T>T getProperty(IPropertyKey k){return (T)props.get(k);}
    public void setProperty(IPropertyKey k,Object v){props.put(k,v);}
    public <T>T getProperty(IPropertyKey k,T d){return (T)props.getOrDefault(k,d);}
    public String getPropertyString(IPropertyKey k,String d){return (String)props.getOrDefault(k,d);}
    public String getName(){return "Offline";}
    public MixinEnvironment.CompatibilityLevel getMinCompatibilityLevel(){return MixinEnvironment.CompatibilityLevel.JAVA_8;}
    public MixinEnvironment.CompatibilityLevel getMaxCompatibilityLevel(){return MixinEnvironment.CompatibilityLevel.JAVA_25;}
    org.spongepowered.asm.util.IConsumer<MixinEnvironment.Phase> next;
    public void wire(MixinEnvironment.Phase phase,org.spongepowered.asm.util.IConsumer<MixinEnvironment.Phase> next){this.next=next;}
    public MixinEnvironment.Phase getInitialPhase(){return MixinEnvironment.Phase.PREINIT;}
    public boolean isValid(){return true;}
    public IClassProvider getClassProvider(){return this;}
    public IClassBytecodeProvider getBytecodeProvider(){return this;}
    public ITransformerProvider getTransformerProvider(){return null;}
    public IClassTracker getClassTracker(){return null;}
    public IMixinAuditTrail getAuditTrail(){return null;}
    public IFeatureValidator getFeatureValidator(){return IFeatureValidator.ALLOW_ALL;}
    public IAdviceProvider getAdviceProvider(){return IAdviceProvider.GENERIC;}
    public Collection<String> getPlatformAgents(){return List.of();}
    public IContainerHandle getPrimaryContainer(){return new ContainerHandleVirtual("offline");}
    public InputStream getResourceAsStream(String name){return Offline.class.getClassLoader().getResourceAsStream(name);}
    public ILogger createLogger(String name) {
        return new LoggerAdapterConsole(name) {
            @Override public void log(Level level, String message, Object... args) {
                // The startup banner includes the absolute path of the local Mixin JAR.
                if (level != Level.INFO) super.log(level, message, args);
            }
        };
    }
    public URL[] getClassPath(){return new URL[0];}
    public Class<?> findClass(String name) throws ClassNotFoundException {return findClass(name,false);}
    public Class<?> findClass(String name,boolean init) throws ClassNotFoundException {
        if (name.startsWith("net.minecraft.") && init) throw new IllegalStateException(name);
        return Class.forName(name,init,Offline.class.getClassLoader());
    }
    public Class<?> findAgentClass(String name,boolean init) throws ClassNotFoundException {return findClass(name,init);}
    public ClassNode getClassNode(String name) throws IOException,ClassNotFoundException {return getClassNode(name,false,0);}
    public ClassNode getClassNode(String name,boolean t) throws IOException,ClassNotFoundException {return getClassNode(name,t,0);}
    public ClassNode getClassNode(String name,boolean t,int flags) throws IOException,ClassNotFoundException {
        var node=new ClassNode();
        try(var in=getResourceAsStream(name.replace('.','/')+".class")) {
            if(in==null)throw new ClassNotFoundException(name);
            new ClassReader(in).accept(node,flags);
        }
        return node;
    }
    public static void main(String[] args) throws Exception {
        MixinBootstrap.init();
        Offline service=(Offline)MixinService.getService();
        service.next.accept(MixinEnvironment.Phase.INIT);
        service.next.accept(MixinEnvironment.Phase.DEFAULT);
        var env=MixinEnvironment.getCurrentEnvironment();
        env.setSide(MixinEnvironment.Side.valueOf(args[0]));
        env.setOption(MixinEnvironment.Option.DEBUG_INJECTORS,true);
        env.setOption(MixinEnvironment.Option.DEBUG_TARGETS,true);
        env.setOption(MixinEnvironment.Option.DEBUG_UNIQUE,true);
        env.setOption(MixinEnvironment.Option.DEBUG_VERBOSE,true);
        if (env.getSide() != MixinEnvironment.Side.valueOf(args[0])) {
            throw new IllegalStateException("Unexpected Mixin side " + env.getSide());
        }
        String file="playerengine.mixins.json";
        Mixins.addConfiguration(file);
        var t=service.getInternal(IMixinTransformerFactory.class).createTransformer();
        var cfg=JsonParser.parseReader(new InputStreamReader(service.getResourceAsStream(file))).getAsJsonObject();
        String pkg=cfg.get("package").getAsString();
        var targets=new LinkedHashMap<String,List<String>>();
        int mixinCount=0, checks=0, members=0;
        Map<String,Integer> hooks=new TreeMap<>();
        Map<String,Integer> expected=new TreeMap<>();
        for(String n: List.of("applyDamage","playerengine$addCompanionTempt","onBlockWasChanged","shutdownPathingOnUnloading","onItemDamageSet","cancelAiTick","aicompanion$neverBlockDuringCompanionTick","shutdownBaritoneExecutor")) expected.put(n,1);
        expected.put("onInit",7);
        expected.put("onEntityAnimation",2);
        if(args[0].equals("CLIENT")) for(String n:List.of("onBreakUpdate","cancelBlockBreaking","onCollideWithEntity")) expected.put(n,1);
        for (String field:List.of("mixins",args[0].toLowerCase(Locale.ROOT))) {
            if (!cfg.has(field)) continue;
            for (var e:cfg.getAsJsonArray(field)) {
                String mixin=pkg+"."+e.getAsString();
                var cn=service.getClassNode(mixin);
                var annotation=cn.invisibleAnnotations.stream().filter(a->a.desc.equals("Lorg/spongepowered/asm/mixin/Mixin;")).findFirst().orElseThrow();
                String target=((org.objectweb.asm.Type)((List<?>)annotation.values.get(1)).get(0)).getClassName();
                var vanilla=service.getClassNode(target);
                var shadow="Lorg/spongepowered/asm/mixin/Shadow;";
                for (var f:cn.fields) if(f.visibleAnnotations!=null&&f.visibleAnnotations.stream().anyMatch(a->a.desc.equals(shadow))) {
                    var v=vanilla.fields.stream().filter(z->z.name.equals(f.name)&&z.desc.equals(f.desc)).findFirst().orElseThrow();
                    if(((f.access^v.access)&Opcodes.ACC_STATIC)!=0)throw new IllegalStateException("static mismatch "+f.name);
                    if(f.visibleAnnotations.stream().anyMatch(a->a.desc.endsWith("/Final;"))!=((v.access&Opcodes.ACC_FINAL)!=0))throw new IllegalStateException("final mismatch "+f.name);
                    System.out.println("  shadow field "+target+"."+f.name+" "+f.desc);
                    members++;
                }
                for(var m:cn.methods) if(m.visibleAnnotations!=null) for(var a:m.visibleAnnotations) {
                    boolean accessor=a.desc.endsWith("/Accessor;");
                    boolean invoker=a.desc.endsWith("/Invoker;");
                    if(!accessor&&!invoker&&!a.desc.equals(shadow))continue;
                    String n=invoker||accessor?(String)a.values.get(a.values.indexOf("value")+1):m.name;
                    String d=accessor?Type.getReturnType(m.desc).getDescriptor():m.desc;
                    boolean exists=accessor?vanilla.fields.stream().anyMatch(z->z.name.equals(n)&&z.desc.equals(d)):vanilla.methods.stream().anyMatch(z->z.name.equals(n)&&z.desc.equals(d));
                    if(!exists)throw new IllegalStateException("unresolved "+target+"."+n+" "+d);
                    System.out.println("  "+(accessor?"accessor":invoker?"invoker":"shadow method")+" "+target+"."+n+" "+d);
                    members++;
                }
                targets.computeIfAbsent(target,k->new ArrayList<>()).add(mixin);
                mixinCount++;
            }
        }
        boolean client = args[0].equals("CLIENT");
        if (mixinCount != (client ? 17 : 15) || targets.size() != (client ? 13 : 11)
                || members != (client ? 16 : 15)) {
            throw new IllegalStateException("Unexpected mixin / target / member counts: "
                    + mixinCount + " / " + targets.size() + " / " + members);
        }
        for (var pair:targets.entrySet()) {
            String target=pair.getKey();
            var orig=service.getClassNode(target);
            if (orig.version!=69) throw new IllegalStateException("unexpected class file version "+orig.version);
            byte[] bytes;
            try (var stream=service.getResourceAsStream(target.replace('.','/')+".class")) {bytes=stream.readAllBytes();}
            byte[] transformed=t.transformClass(env,target,bytes);
            if (Arrays.equals(bytes,transformed)) throw new IllegalStateException("unchanged "+target);
            var after=new ClassNode();
            new ClassReader(transformed).accept(after,0);
            var applied = after.methods.stream().filter(m->m.visibleAnnotations!=null)
                    .flatMap(m->m.visibleAnnotations.stream())
                    .filter(a->a.desc.equals("Lorg/spongepowered/asm/mixin/transformer/meta/MixinMerged;"))
                    .map(a->(String)a.values.get(a.values.indexOf("mixin")+1)).distinct().sorted().toList();
            if (!applied.equals(pair.getValue().stream().sorted().toList())) throw new IllegalStateException("mismatch "+pair+" "+applied);
            System.out.println("OK "+target+" "+applied);
            for (var method:after.methods) {
                if ((method.access & (Opcodes.ACC_ABSTRACT|Opcodes.ACC_NATIVE)) != 0) continue;
                new Analyzer<>(new BasicVerifier()).analyze(after.name,method);
                checks++;
                for (var insn:method.instructions) {
                    if (insn instanceof MethodInsnNode call && call.owner.equals(after.name) && (call.name.startsWith("handler$")||call.name.startsWith("redirect$"))) {
                        hooks.merge(call.name.split("[$]",3)[2],1,Integer::sum);
                        System.out.println("  "+method.name+method.desc+" -> "+call.name);
                    }
                }
            }
        }
        System.out.printf("Members=%d hooks=%s%n",members,hooks);
        if(!hooks.equals(expected))throw new IllegalStateException("expected "+expected+" got "+hooks);
        System.out.printf("OK %s %d mixins %d targets %d verified methods%n",args[0],mixinCount,targets.size(),checks);
    }
}
