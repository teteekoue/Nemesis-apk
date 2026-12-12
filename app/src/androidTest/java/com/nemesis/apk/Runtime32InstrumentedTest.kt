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
        val log=JSONObject(m.callAttr("environment_install_log",distro).toString()).optString("log")
        println("NEMESIS_INSTALL_LOG_BEGIN\n$log\nNEMESIS_INSTALL_LOG_END")
        assertTrue("Install failed: ${r.optString("error")}\n$log",r.optBoolean("success") && r.optBoolean("installed") && r.optBoolean("toolchain_ready"))
        assertTrue(JSONObject(m.callAttr("environment_set",distro).toString()).optBoolean("success"))
        val command="set -e; python3 -c 'import sqlite3,hashlib; print(42)'; node -e 'console.log(49)'; npm --version; git --version; printf 'nemesis123\\n' | su -s /bin/sh -c 'sudo -S -p NEMESIS_PROMPT id -un' nemesis"
        val check=JSONObject(Python.getInstance().getModule("json").callAttr("dumps",m.callAttr("_execute_bash",command,120,null)).toString())
        println("NEMESIS_COMMAND_CHECK=$check")
        assertTrue("Command failed: $check",check.optBoolean("success"))
        val output=check.optString("output")
        assertTrue(output,output.contains("42") && output.contains("49") && output.contains("root"))
    }
    @Test fun alpine32(){installAndVerify("alpine")}
    @Test fun debian32(){installAndVerify("debian")}
}
