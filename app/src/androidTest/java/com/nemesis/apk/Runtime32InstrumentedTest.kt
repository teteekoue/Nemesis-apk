package com.nemesis.apk

import android.os.Build
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.chaquo.python.Python
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

/** Real package install and commands on an unprivileged Android 32-bit guest. */
@RunWith(AndroidJUnit4::class)
class Runtime32InstrumentedTest {
    private fun module(): com.chaquo.python.PyObject {
        val c=InstrumentationRegistry.getInstrumentation().targetContext
        assertFalse("Requires a 32-bit Android process",android.os.Process.is64Bit())
        AgentRuntimeBootstrap.initialize(c,forNemApi=false)
        println("NEMESIS_ABI=${AgentRuntimeBootstrap.processAbi()} ANDROID=${Build.VERSION.RELEASE}")
        return Python.getInstance().getModule("mobile_agent")
    }
    private fun installAndVerify(distro:String){
        val m=module()
        val r=JSONObject(m.callAttr("environment_install",distro).toString())
        println("NEMESIS_INSTALL_RESULT=$r")
        val log=JSONObject(m.callAttr("environment_install_log",distro).toString()).optString("log")
        println("NEMESIS_INSTALL_LOG_BEGIN\n$log\nNEMESIS_INSTALL_LOG_END")
        if (!r.optBoolean("success")) {
            try {
                val rt=Python.getInstance().getModule("proot_runtime")
                val stage=rt.callAttr("_target_path",distro).toString()+".installing"
                for (attempt in 1..12) {
                    val detail=rt.callAttr("_run_guest",stage,"cd /tmp && echo diagnostic > nemesis-debug && chmod 0644 nemesis-debug && rm -f nemesis-debug",120,"syscall-diagnostic",null,null,Python.getInstance().getModule("builtins").callAttr("tuple"),distro,5)
                    val json=Python.getInstance().getModule("json").callAttr("dumps",detail).toString()
                    val response=org.json.JSONArray(json)
                    if(response.getInt(0)!=0) {
                        println("NEMESIS_SYSCALL_FAILURE_BEGIN attempt=$attempt")
                        response.getString(1).lineSequence().forEach { println(it) }
                        println("NEMESIS_SYSCALL_FAILURE_END")
                        break
                    }
                }
            } catch(e:Exception){println("NEMESIS_SYSCALL_DIAGNOSTIC_ERROR=$e")}
        }
        assertTrue("Install failed: $r\n$log",r.optBoolean("success") && r.optBoolean("installed") && r.optBoolean("toolchain_ready"))
        assertTrue(JSONObject(m.callAttr("environment_set",distro).toString()).optBoolean("success"))
        val command="set -e; python3 -c 'import sqlite3,hashlib; print(42)'; node -e 'console.log(49)'; npm --version; git --version; printf 'nemesis123\\n' | su -s /bin/sh -c 'sudo -S -p NEMESIS_PROMPT id -un' nemesis"
        val check=JSONObject(Python.getInstance().getModule("json").callAttr("dumps",m.callAttr("_execute_bash",command,120,null)).toString())
        println("NEMESIS_COMMAND_CHECK=$check")
        assertTrue("Command failed: $check",check.optBoolean("success"))
        val output=check.optString("output")
        assertTrue(output,output.contains("42") && output.contains("49") && output.contains("root"))
        // Repeated applet invocations expose intermittent seccomp argument corruption.
        val stress="set -eu; d=\$(mktemp -d); trap 'rm -rf \"\$d\"' EXIT; i=0; while [ \"\$i\" -lt 40 ]; do echo x > \"\$d/f\"; chmod 0644 \"\$d/f\"; chown 0:0 \"\$d/f\"; ln -s f \"\$d/l\"; rm \"\$d/l\"; i=\$((i+1)); done; ln \"\$d/f\" \"\$d/h\"; echo hardlink > \"\$d/h\"; grep -q hardlink \"\$d/f\"; rm \"\$d/f\"; grep -q hardlink \"\$d/h\"; echo NEMESIS_STRESS_OK"
        val stressResult=JSONObject(Python.getInstance().getModule("json").callAttr("dumps",m.callAttr("_execute_bash",stress,300,null)).toString())
        println("NEMESIS_STRESS_RESULT=$stressResult")
        assertTrue("Repeated chmod/chown/symlink failed: $stressResult",stressResult.optBoolean("success") && stressResult.optString("output").contains("NEMESIS_STRESS_OK"))
    }
    @Test fun alpine32(){installAndVerify("alpine")}
    @Test fun debian32(){installAndVerify("debian")}
}
