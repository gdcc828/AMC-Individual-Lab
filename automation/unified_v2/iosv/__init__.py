import re

def historical_runner(source):
    """Keep the IOL source pin exact, including replaced lines preserved as comments."""
    def original(block):
        return b''.join(re.findall(rb'^ *# IOL: ([^\n]*\n)', block[0], re.M))

    return re.sub(rb'(?ms)^ *# BEGIN IOSv\n.*?^ *# END IOSv\n', original, source)
