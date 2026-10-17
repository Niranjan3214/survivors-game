class animals:
    @staticmethod
    def greeting():
        print("Welcome to the Zoo ")
    @property
    def class_catogory(self):
          return self.catogory
    @class_catogory.setter
    def class_catogory(self,catogory):
         self.class_catogory =catogory
    @property
    def year(self):
     return self.age
    @year.setter
    def year(self,value):
        if(value>0):
         self.year = value
        else:
            print("The age most be  Above Zero ")
    def __init__(self):
       self.name = input("Enter the name of Animal\n you want to see:") 
    def eating(self):
        self.greeting()
        self.eat = input("What Food you want to give to animal:")
        print(f"the food {self.eat} was Yumm Yumm ")

class Bird(animals):
    @property
    def activity(self):
       return self.activity
    @activity.setter
    def activity(self,action):
        self.activity = action
        action = input("Enter which activity does this bird is doing")
    def fly(self):
         print("The bird is flying {self.name}")    
class Mammals(animals):
    def see(self):
        print(f"you are seeing{self.name}")
        print(f"the age of animal is {self.age}")
    
    
        
Animals = animals()
Animals.eating()
Animals.catogory = input("Enter the class of animal like Mammals,Fishes,Aves etc:")   
Animals.year = (input("Enter the age of animal:"))

         