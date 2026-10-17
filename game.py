class player:
    
    @staticmethod
    def greating():
        print("Hello Survivers \n Welcome to the game \n Please insert the below information")
    
    def __init__(self):
        self.greating()
        self.email = input("Enter the Email for registration:")
        self.game_name = input("Enter the game name of player:")
Player= player()  
        
class character:
   health = "200"
   @staticmethod
   def introduction():
       print("The character are Mage,Warrior and Archer:")
       print("Warrior = Health become 250 \t Mage =Health recovr by 2hp/sec Archer = Rate of fire increase by 10% " )

   def __init__(self,name,hp=200,fire=100):
       self.name = name
       self.hp = hp
       self.fire = fire
       name =input("Enter the character name \nWhich you want to select")
   @property
   def aid(self):
     return self.medikit
   @aid.setter
   def aid(self,medikit):
       self.medikit = medikit
       if self.medikit == "medikit":
           self.hp += self.hp * 30 / 100

@staticmethod   
def greting():
   print("The character are Mage,Warrior and Archer:")
   print("Warrior = Health become 250 \t Mage =Health recovr by 2hp/sec Archer = Rate of fire increase by 10% " )
   
Name = input("Enter the character name \nWhich you want to select").capitalize().strip()




match Name:
 case "Mage":
  class Mage(character):
     def __init__(self):
        super().__init__(Name)
        print(f"the name of character is{self.name}")
        self.active =   input("skill for using skill")
     def Skill(self,hp=200):
      if(self.active == "skill"):
       self.hp = hp
       hp += 2
       return hp
      else:
        print("NO skill activated")
  mage = Mage()
  print("Skill result:", mage.Skill())
        
 case "Warrior":
  class  Warroir(character) :
    def __init__(self):
      super().__init__(Name)
      print(f"the name of characte is{self.name}")
      self.active =  input("skill for using skill")
    def Skill(self,hp=200):
      if(self.active == "skill"):
                self.hp = hp
                hp = 250
                return hp
      else:
       print("No skill activated")
  warroir = Warroir()
  print("Skill result:",warroir.Skill())
    
 case "Archer":       
  class Archer(character):
    def __init__(self):
        super().__init__(Name)
        print(f"the name of character is{self.name}") 
        self.active =  input("skill for using skill")
    def Skill(self,fire=100):
        if(self.active == "skill"):
           self.fire = fire
           fire += 10
        
        else:
         print("no skill activated")
  archer = Archer()  
  print("Skill result:",archer.Skill())   










        
    