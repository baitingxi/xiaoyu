import tkinter as tk
r = tk.Tk(); r.withdraw()
print("Tk 看到的屏幕:", r.winfo_screenwidth(), "x", r.winfo_screenheight())
r.destroy()
